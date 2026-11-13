# 真实运行前非作者技术审查

2026-11-13，非作者 AI `final_source_review` 独立只读核对：

- `server_experiment.py` SHA256：`1aeecfbdde662adbbd72d124b9cf732b562a739b0b086e8e7d573b7756ce90ed`。
- `collect_closed_entries.py` SHA256：`477ce38fdbe25520c23662274236a12f5b6cc59916f59c08ba06705fc11a2a47`。
- 固定 D03 pack SHA256：`2dfa1f8450ec3967db1ef7155be22ec46c47bbda07d6c5de5f1e6e9b5a032e38`，590 字节，仅三个已审无害历史提交的可达对象。

结论：**批准在指定 B04 专用运行时进行受控真实实验**。审查者实际运行 10 项控制器与 8 项入口采集器回归，全部通过。无必须先修才能运行的问题。仅运行外置准入绑定的固定脚本、对象、daemon、镜像；容器 network=none、无发布端口/宿主挂载/socket，使用临时数据库和测试身份，核对限额/NNP，精确清理。

这不是最终验收批准，也不是 B/D 人类签署。报告必须保留升级等真实 NOT_RUN；状态实验不确定时维持 NOT_PROVEN；不把配置关闭说成执行恢复，不声明本控制器 SIGKILL 孤儿恢复已验。首轮审查发现的创建超时清理、错误 HTTP 假通过、API 正控及无反例硬下结论均已在上述源版本修复。

非作者 `final_source_review` 随后只读批准诊断版本 `fe4ddb7da57da74142e8fa8076c954fc80363e01cd28595cd9cbb02414297146`：仅新增接收观察中的引用/OID、退出码、固定错误布尔和输出摘要，不改变操作、凭据或判据。允许同类不含原始响应/日志/凭据的诊断增量，仍需更新准入摘要并记录差异；任何操作、hook 或判据改变另行审查。

诊断增量：读取固定 hook 可执行位、目标 tmpfs 的 noexec 标志和 hooksPath 是否存在，不记录原始配置或日志。

非作者 AI `mount_review` 独立复核并批准根因修复版本 `e49564c3f4989228c3d36d24c929e52273b2fa9cb3b1251401b15c89b5e0902f` 受控运行：仅一次性副本的数据 tmpfs 显式 exec 并断言非 noexec，使维护 hook 可执行；custom hooks 仍关闭，其他隔离/准入边界保持。审查者实际重跑 10 项控制器回归及差异检查通过。这不是最终验收；noexec 失败须保留并成为 B08 部署检查项。

非作者 AI `mount_review` 批准扩展版本 `4cd991530240e685c650aa3a2c1861061e8fa9bc398cc2da66cba0115dc392b0` 受控运行，实际重跑 10 项控制器回归通过。新增仅为固定 ALLOW 的有界故障注入和错误 head 字段反例；必须保留 `PASS_FIXED_FAULT_INJECTION` 分类，不冒充扫描器、依赖离线或完整候选授权验收。原隔离、外置准入及精确清理保持。

非作者 `mount_review` 准入兼容版本 `9ec078b9441ab8ce417a278734d97ea647c2d5269f6b1dd601def88307f91196`，实跑 10 项控制器回归通过。锁定镜像的 BusyBox timeout 实测返回 143，仪表同时认可 GNU 124 与 BusyBox 143；固定 marker、真实非零拒绝、时限和引用不变判据均保留。仅修复有界测试工具兼容性，不降低安全门禁。
