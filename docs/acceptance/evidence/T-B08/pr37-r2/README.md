# PR #37 R2：B08 跨 UID 同步修复

2026-11-18，核对 PR #37 最新描述、[审计报告](../../../../governance/audits/2026-11-18-repository-cleanup.md)、正式同步器及 [C08 原始复现](https://github.com/herspacefly/LuoJiaKaiYuan/blob/e4664d86fd28ec3db36d4c4c4941684f5627d564/docs/acceptance/evidence/T-C08/platform-control-ownership-repro.txt)。PR 输入 SHA 为 `8c649f71fb38470c732c6797fa7be3a0e421b87b`；问题仍存在，正式 `_git_config` 写入会把私有配置变为 root 所有。只修复 R2，不处理 R1/R3/R4/R5。

正式 B08 CLI 现按每个已盘点仓库的精确绝对路径临时设置命令级 `safe.directory`，隔离调用方/全局/系统 Git 配置，仅操作本地配置。写入后的 `finally` 恢复原 uid/gid/mode，包括 Git 非零退出和超时；恢复失败拒绝。配置符号链接、硬链接和非普通文件拒绝，既有 hook 调用链、`core.hooksPath` 与完整性设置核验保留。无新依赖、接口、配置或数据库迁移。

| 证据 | 实际结果 |
| --- | --- |
| [before-tests.txt.gz](before-tests.txt.gz) | 修复前新增回归的初版：35 项，8 个失败（含 subTest）。真实 root 写入将 uid1000/gid1002/0600 变为 root/root/0600；正式 CLI、失败/超时路径与配置链接拒绝均能检出缺陷。gzip 内原始字节和最初的测试代码行号完整保留；最终测试进一步核对隔离外部配置、恢复权限位，并将超时错误断言改为稳定拒绝码 |
| [root-tests.txt](root-tests.txt) | 修复后 root 运行 35 项全部通过、无跳过。真实 Git 检查 dubious ownership；正式 CLI sync 两次、verify 一次，每次均保持 uid1000/gid1002/0600，并以原 uid/gid 真实读取配置；重复同步字节相同。调用方含通配信任和 hooksPath 的配置既未被采用也未被改写 |
| [user-tests.txt](user-tests.txt) | 普通 uid1000 运行 35 项，23 项通过，12 项 root 专用测试明确跳过；不把跳过算作跨 UID 验证 |
| [platform-tests.txt](platform-tests.txt) | 平台现有测试全量回归，数量与实际结果见日志及 [verification.json](verification.json) |
| [ai-review.md](ai-review.md) | 独立 AI agent 技术审查，无阻断发现；未要求人工审查或签名 |
| [followup-verification.json](followup-verification.json) | 后续核对：当前源码与全部 R2 证据摘要一致；Docker 探测退出 1，Gitea/API 联调未运行，无新增运行测试 |
| [verification.json](verification.json) | 环境、输入 SHA、源码/测试及日志摘要、实际命令、退出码与未运行范围 |

失败/超时回归先运行真实 Git 并确认它已原子替换为 root 所有，再注入非零返回或 `TimeoutExpired`，同时改变权限位，验证元数据恢复和错误继续传播；这是故障注入测试，不声称真实 Git 在该时点自行超时。所有权恢复失败同样由注入验证，不能输出成功。

复跑命令（仓库根）：

```sh
python3 -B -m unittest discover -s infra/platform -p 'test_b08*.py' -v
python3 -B -m unittest discover -s infra/platform -p 'test_*.py' -v
# 在本地测试环境以 root 执行：
python3 -B -m unittest discover -s infra/platform -p test_b08_receive.py -v
```

本次 root 通过本地 WSL 的 `wsl.exe -d Ubuntu-24.04 -u root` 运行，不使用服务器；所有异 UID 文件仅在自动清理的临时仓库中创建。环境为 Python 3.12.3、Git 2.43.0。无 Docker 扫描、Gitea HTTP/PR API 联调或生产部署；未重跑历史 B08 全套接收演练。原报告不改时间、摘要或通过标志，本轮本地回归不替代这些历史报告。

维护仍须关闭全部写入口并停止 receive/其他配置写入，不能在并发配置修改中使用同步器。若旧版已经损坏现存配置所有者，需要从可信记录确认正确 uid/gid/mode 后恢复；新版只保持执行前元数据。后续 C08 可直接调用正式 B08 入口，无须在新集成中复制私有 `_git_config` 替身；PR #35 既有 staging 适配本次未修改，生产和合并仍不在本次授权范围。

本次后续核对以源码 `37f1e3d16bdfe0658eccd2a041633da0d98a58ac` 为准。任务卡、交接和原评审均将 Done 限于单服务器固定无害演示；R2 不改变接收策略或扩大入口。现有本地证据覆盖该配置所有权缺陷，未发现具体可复现的未解决 R2 问题。额外 Gitea PR API 回读可验证上层症状，但不是重新定义原定 Done 的条件，也不能从本地通过推导 API 已通过。当前 Docker 的 WSL 集成不可用，退出码 1 已保留；未创建环境、未请求服务器操作、未执行联调。恢复获准的本地隔离容器环境后，才可用临时 Gitea、临时仓库和固定无害输入比较同步前后 API 返回及元数据；此方案尚未执行，不开放未覆盖入口。
