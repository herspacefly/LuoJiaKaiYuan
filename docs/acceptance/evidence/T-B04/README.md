# T-B04 证据索引

当前已完成本地实现、静态/单元检查、官方镜像摘要锁定和测试 ECS 文件部署。专用 ECS 的节点预检、动态探针、四类拒绝、两次销毁和资源限制输出仍为 **NOT_RUN**；因此本目录不能作为 B04 动态验收通过、扫描可运行或 CI 可运行的证明。

| 证据 | 状态 | 说明 |
| --- | --- | --- |
| `local-checks.json` | PASS（2026-11-11 本地快照） | 策略/JSON/编译及 33 项合成输入单元测试；覆盖临时 canary 生命周期、实际资源负例结果校验和超时清理，但不调用 Docker |
| `environment-observation.json` | OBSERVED | 阶段 2 对测试 ECS 的只读事实；未部署文件、未运行探针 |
| `stage4-deployment.json` | DEPLOYED_PARTIAL | 官方摘要、制品传输哈希、正式文件用途和可删除 AppleDouble 文件；预检/动态测试未运行 |
| `deployment-manifest.json` | PASS | 固定源码提交的八文件干净制品已传输、逐文件 SHA-256/权限通过；旧版备份与 8 个保留 AppleDouble 文件已记录 |
| `node-preflight-before.json` | PASS | 最新八文件安装后的真实 ECS 只读预检；10 项检查全 true、`ready=true`，主机名/网络地址已脱敏 |
| `image-build.json` | PASS | 锁定基础摘要、节点基础 image ID、最新版探针不可变 image ID、安全标签/身份/入口；旧版悬空镜像按不删除要求保留 |
| `d-review-plan.md` | PENDING | 提交 D 的独立复核范围；不是评审签字 |
| `dynamic-probe.json` | NOT_RUN（文件尚不存在） | 阶段 4 才能由专用节点生成 |

基础镜像已按 Docker Hub 官方 `linux/amd64` 平台摘要取得，节点 RepoDigest 与锁定值一致；最新版探针镜像已构建并固定不可变 image ID。节点预配置多个 Registry Mirror，因此内容摘要已证明、Docker Hub 直连传输路径未证明。部署目录中八个 `._*` 文件是 macOS AppleDouble 元数据副本，可以安全删除且不参与运行；本轮按用户指示保留。

动态报告至少应同时包含：节点预检、控制面 canary 前置可达及退出后监听关闭证明、不可变基础镜像和本地 image ID、四类连接拒绝、UID/GID、禁用路径、无非回环路由、CPU 节流、内存/PID/tmpfs 超限拒绝、墙钟超时清理、两次标记无残留、任务标签容器余量为零，以及策略和探针 SHA-256。证据必须脱敏，不保存 Token、密码、目标地址以外的网络详情或环境变量值。
