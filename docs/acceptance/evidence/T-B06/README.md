# T-B06 备份恢复验收证据

本轮单服务器、固定无害样例的恢复演练已通过。原 PR 代码审查发现并修复了空目录丢失、hook 权限漂移、恢复锁仅停留在 JSON、未覆盖的 Compose 覆盖配置以及旧长期登录凭据复活等问题。详见 [代码审查](review.md)。

- [acceptance.json](acceptance.json)：受限范围结论、10 项源码摘要绑定和授权边界；实际源码为 `a3949014bd94b9f5e25aaf5d941d83b22c9f34a5`。
- [real-results.json](real-results.json)：9 组真实检查，包括 PostgreSQL 两库、SHA/tag/PR/Issue/ACL、native 登录、clone、旧 Token/cookie 拒绝、空 Git 仓库、B08/SC-09、重启及精确清理。
- [local-tests.json](local-tests.json)：本次 WSL Python 3.12 下 76 项单元/协议替身检查及 CLI/编译检查；不替代真实演练。
- [history/](history/)：原作者 macOS 检查及本次四次失败的原始脱敏报告。失败未改写为成功；每次临时资源清理均为 PASS。

本次备份约 7.4 秒；模拟故障时最近 checkpoint 的年龄为 7.437 秒，恢复到完成对象/权限/安全策略及重启复验为 129.805 秒。二者符合候选 RPO 24 小时 / RTO 2 小时，结论只适用于此次小样例，不证明日备份已调度或生产 SLA。

恢复后的公共代理始终拒绝；B08 正反例仅走重新绑定的受控 loopback 白名单网关，并调用真实 D08 固定扫描。恢复后主库和 integration 审计对象保留，临时 Runner/C04/扫描回调未部署，旧任务不会自动启动。附件/LFS/Packages 在审定配置关闭，不伪造已恢复对象。

真实秘密包、恢复数据和临时身份未进入仓库。演练项目的容器、卷、网络、admission socket、控制器及含秘密工作目录均清理，既有平台保留。额外的源码/传输文件和 Git 分支收尾另在本次交付核对。

本次为 AI 代码审查与负责人明确授权自审合并，没有额外独立人类复审，也没有冒签 A/B/C/D 领域审批。
