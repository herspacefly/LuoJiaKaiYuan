# T-B04 证据索引

当前已完成本地实现、静态/单元检查、官方镜像摘要锁定、测试 ECS 部署、前后节点预检和受审动态套件。节点 Docker 从初测的 26.1.3 更新为 29.9.3 后，已用未变化的正式八文件和不可变探针镜像重新完成完整动态套件及事后预检。四类拒绝、两次销毁、实际资源限额、墙钟超时和失败关闭反例均有真实输出；D 具名独立复核仍为 **PENDING**，因此不能把 B04 写成最终验收通过，也不能启动扫描器、CI 或任意仓库代码。

| 证据 | 状态 | 说明 |
| --- | --- | --- |
| `local-checks.json` | PASS（2026-11-11 本地快照） | 策略/JSON/编译、36 项合成输入单元测试及 handoff Schema 验证；本地测试不调用 Docker |
| `environment-observation.json` | OBSERVED | 阶段 2 对测试 ECS 的只读事实；未部署文件、未运行探针 |
| `stage4-deployment.json` | DYNAMIC_PASS_REVIEW_PENDING | 官方摘要、制品传输、最终部署和动态结果摘要；D 复核仍待执行 |
| `deployment-manifest.json` | PASS | 固定源码提交 `a0b3004…` 的八文件干净制品已传输、逐文件 SHA-256/权限通过；旧版备份与 8 个保留 AppleDouble 文件已记录 |
| `node-preflight-before.json` | PASS | 初次固定八文件安装后的真实 ECS 只读预检；10 项检查全 true、`ready=true`，主机名/网络地址已脱敏；最终状态见事后预检 |
| `image-build.json` | PASS | 锁定基础摘要、节点基础 image ID、最终探针不可变 image ID、安全标签/身份/入口和镜像内文件权限；旧镜像按不删除要求保留 |
| `dynamic-probe.json` | PASS | 四类目标宿主前置可达、两轮隔离拒绝、无非回环路由/禁用路径、实际 CPU/内存/PID/tmpfs 限额、墙钟超时和最终零残留 |
| `runtime-revalidation.json` | PASS_REVIEW_PENDING | Docker 29.9.3 与授权安装宿主工具后的完整动态套件、正式八文件哈希一致和 10/10 事后预检；D 复核仍待执行 |
| `failure-closed.json` | PASS | 缺少拒绝类别、可变镜像与凭据环境注入均被拒绝，且未留下任务容器 |
| `node-preflight-after.json` | PASS | suite 完成后 10 项检查全 true、仅监听 22、无已有容器；主机名/地址已脱敏 |
| `d-review-plan.md` | PENDING | 提交 D 的独立复核范围；不是评审签字 |

基础镜像已按 Docker Hub 官方 `linux/amd64` 平台摘要取得，节点 RepoDigest 与锁定值一致；最新版探针镜像已构建并固定不可变 image ID。节点预配置多个 Registry Mirror，因此内容摘要已证明、Docker Hub 直连传输路径未证明。部署目录中八个 `._*` 文件是 macOS AppleDouble 元数据副本，可以安全删除且不参与运行；本轮按用户指示保留。

动态证据固定到源码提交 `a0b3004f9fac6a42f968321ac49ddfe49d10a028`、策略 SHA-256 `6ebea2…e152`、探针 SHA-256 `c6005f…3ee` 和不可变镜像 `sha256:e2159c…0bce`。`runtime-revalidation.json` 保留初测证据不变，并证明相同输入在 Docker 29.9.3 下再次通过。数据库/管理网是节点私网短生命周期无数据 canary，不是真实 B02 服务；元数据与非白名单端点只证明节点控制面可达、隔离作业内不可达。证据不保存 Token、密码、地址或环境变量值。

本目录证明 B 侧 AC-ISO 基础动态项已具备独立评审输入；不证明 D 已批准、生产节点已加固、扫描器/CI 已实现，亦不授权在该节点运行仓库或用户代码。
