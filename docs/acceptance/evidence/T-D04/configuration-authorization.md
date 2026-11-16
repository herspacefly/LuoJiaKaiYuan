# T-D04 两文件修复授权

本文件只记录2026-11-15原始两文件许可；当前2026-11-16继续原PR的修复、运行时维护、结项/合并与精确清理授权见[user-authorization.md](user-authorization.md)。

2026-11-15，当前用户在本会话对具体权限问题回答：

> 授权应用两文件补丁并复验

被批准的具体问题是：应用 `docs/acceptance/evidence/T-D04/runner-fixes.patch`，仅修改 B 的 `infra/runner/actions_demo.py`、`infra/runner/actions_suite.py`，并在本轮受限演示中复验原生取消、排队和启动失败清理。补丁事前已通过23项新增与86项已有本地回归。该授权不包含平台网络恢复、平台重启或运行时网络方案确认；`docker0` 缺陷仍交 B。

实施者：协助 JJLR7 的 D角色 AI；维护者 B；真实人类领域评审尚未取得，不把实施许可当验收批准。按已核对的 B 文件无并行改动状态应用补丁，不修改其他 B 路径或隐含扩大远端权限。
