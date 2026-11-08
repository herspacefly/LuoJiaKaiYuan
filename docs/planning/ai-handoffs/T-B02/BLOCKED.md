# T-B02 阻塞

- **联调/真实部署**：本轮 WSL 的 Docker CLI/Engine 不可用，当前 Server 版本未知；旧 PR 的 29.9.2 是历史快照。`up` 与 `verify_runtime.py` 非零拒绝，没有创建平台容器。先启动现有 Desktop、启用当前 Ubuntu 的 WSL integration，读取真实版本/API、资源限制和 Swarm 状态。29.9.3 当前是脚本候选安全门槛，**没有证明它是 B02 功能最低版本**，不应先要求升级才做兼容判断，详见[版本适用性复核](../../../acceptance/evidence/T-B02/docker-version-assessment.md)。本轮尚保留原安全拦截；应按实际宿主和补丁适用性在本 PR 修订，再由 B AI 运行正常 check/pull/up 和持久化探针。49 项单元/协议替身、官方独立 Compose 5.7.0 的真实配置检查、官方 manifest 重查和原生 Caddy/TLS 已独立通过；未安装第二套 Engine、重启共享环境或关闭安全检查。
- **验收/采用**：三个镜像 index/amd64 摘要已核实；签名验真、SBOM/镜像内完整依赖许可与供应链审核、正式核心采用及 C/D 接入/安全领域非作者评审仍未完成。A/B/C/D 对明确 SHA 记录实际结论后再判断，AI 技术复核不代签。当前无真实 Gitea/PG 健康、数据库权限及 down/up 数据保留结果。
- **验收/SSH 与写入口**：当前维护模式主动关闭 SSH、Git HTTP、登录 POST、注册、仓库写入与其他未覆盖路由。SSH 正向连接/clone/push 未运行，不能以关闭成功冒充完成。B04/C07/B08 及相应评审满足后由 B AI 提交受控开放方案并实测；本次不提前实现后续任务。
- **跨机联调**：尚无供 C/D 使用的测试地址、角色/账号、OAuth/Webhook 注入材料和独立执行节点。当前只有各人独立 clone/本地复现方案；B 后续提供网络范围、版本/SHA、数据归属与重置约定，不把 localhost 当跨机实例。

交付通道为同一任务分支和真实 Draft PR #15；未合并，implementation_ready=true / integration_ready=false / acceptance_ready=false。当前 GitHub 认证为 JJLR7，按用户要求接续 B02，不冒签原作者、B 成员或非作者评审。
