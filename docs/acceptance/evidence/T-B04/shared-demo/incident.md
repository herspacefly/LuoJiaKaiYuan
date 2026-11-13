# T-B04 共机复验发现与修复

本记录保留真实失败，不把旧 PASS 套到修正后的运行时。最终结论只以当前源码对应的共机、重启和事后报告为准。

1. **2026-11-12 的初次共机 suite**：两轮网络/挂载/身份探针、资源反例、超时与取消通过；随后核验发现两个 Docker daemon 实际复用了平台 containerd 地址/namespace，因此该次结果只保留为历史，不能作为最终专用运行时验收。
2. **2026-11-13 09:55 自动回收检查失败**：`systemctl restart` 返回时回收单元尚在 activating，旧检查立即判断失败；脚本 finally 手工回收与自动单元争锁。现场孤儿由 finally 收回，但自动单元报 concurrency，故不记自动回收通过。已增加最多 20 秒的状态等待，pending 时不抢锁，自动成功后保留原 journal。
3. **containerd 4 配置兼容问题**：最初沿用顶层 `[grpc]`，二进制虽然能解析 TOML，却忽略了监听字段，私有进程误绑定默认 socket，专用 Docker 启动超时。已改为实际版本的 server plugin gRPC/ttrpc 字段；setup 同时检查源 TOML 和二进制 effective config dump，不再把语法正确当作配置生效。
4. **10:06 平台接口恢复**：先停止本任务误绑定的 containerd，随后重启原 `containerd.service` 控制进程以恢复其 socket。原单元 `KillMode=process`；三个业务容器的 ID（Caddy `14eb79e42952`、Gitea `488bdc011a78`、PostgreSQL `a2c5b31477c8`）、约 10 小时运行时长与健康状态保持不变。没有重启宿主或业务容器；这一控制接口恢复动作如实保留，不表述为“从未操作平台服务”。
5. **Docker namespace 选项差异**：现场 Engine 接受文档中的 JSON 复数键却未应用插件 namespace，单数 JSON 键又被其 validator 拒绝。最终使用已验证的显式 CLI 参数；实际 API 必须精确返回私有地址、`luojia-b04` 和 `luojia-b04-plugins`，否则执行 API 在创建前拒绝。没有放宽检查来消除失败。

修复后的私有 containerd 有独立进程、root/state/socket，Docker 有独立 exec-root/data-root；全局运行锁所在目录跨服务重启保留。配置/镜像/源码漂移、缺覆盖或缺日志仍拒绝。历史原始报告及失败日志保留于 `history/`（`initial-restart.json` 保留原日志全文与原始字节 SHA-256，可逐字节恢复）；最终重跑结果单列，不混同。
