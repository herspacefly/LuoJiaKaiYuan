# 项目维护脚本边界（B）

本目录当前提供 T-B06 备份/恢复工具和 T-B07 复现维护工具，只处理平台持久对象、可信运维输入和审查过的配置验证，不收录上传仓库自动执行器。`tb07_preflight.py` 是只读的复现预检和操作清单查看器；它不启动 Docker、不读秘密、不联系服务器，也不执行仓库内容。

新增脚本须写用途、参数、操作对象、前置环境、退出码和使用示例；有真实数据影响时提供 dry-run/对象确认与恢复说明。Windows 路径用 LiteralPath 并检查范围，禁止不明进程终止或跨目录递归清理。

备份脚本必须与 [AC-RECOVERY](../docs/acceptance/criteria.md) 的空白恢复验证成套交付；配置脚本不能把真实凭据输出到日志。服务相关辅助脚本由对应服务所有者参与评审，不能仅因放在 scripts 就绕过目录和接口规则。

## T-B06 工具

- `tb06_recovery.py`：维护收据校验、数据/秘密分包、逐成员读回、空白目标标记和锁定态恢复。
- `tb06_platform_backup.py`：按真实 Compose 布局停入口、逻辑导出 PostgreSQL、复制停止容器的持久树；不会自动恢复源服务。
- `tb06_platform_restore.py`：只向新项目/新卷应用已验证 checkpoint，完成后全部服务仍停止。
- `test_tb06_recovery.py`、`test_tb06_platform.py`：可信合成输入的单元/协议替身测试，不联系 Docker。
- `verify_tb06_recovery.py`：在已核对的演示服务器用 Python 3.12/root 创建自己的临时源平台和空白恢复目标，真实比对数据、登录、clone、ACL、B08/SC-09、重启及 RPO/RTO；只清理自身资源。需现有审定 D08 部署，参数为 `--d08-root`、`--report`，成功退出 0、检查失败退出 1。完整命令及版本边界见下方手册。

完整参数、对象、失败恢复、队列暂停和真实验证顺序见 [T-B06 维护手册](../infra/platform/backup-recovery.md)。秘密备份包不得进入仓库或验收附件。

## T-B07 工具

T-B07 本地预检：

```bash
python3 scripts/tb07_preflight.py check --level local
python3 scripts/tb07_preflight.py show source-preflight
```

`integration` 级别要求 B06 的备份/恢复文件已经合入当前树，并核对前置交接和 B06 验收源码摘要；缺项或漂移返回退出码 3 和 `BLOCKED`。`tb07_server_rehearsal.py` 提供精确平台只读检查、脱敏日志摘要和显式维护停机演练；`tb07_upgrade_rehearsal.py` 只在 B06 固定备份恢复副本演练锁定的 28.3.0 → 28.4.0，并从同一个旧 checkpoint 在另一空白项目回退；实际版本、数据、权限、凭据失效和真实 D08/B08 门禁均须验证。新镜像锁不替换现役锁。真实 Runner、备份恢复及验收仍按 [操作手册](../infra/operations.md)执行，不能把源码检查 PASS 当运行通过。
