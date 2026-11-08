# T-B02 AI 技术复核记录

日期：2026-11-08，Asia/Shanghai。原 PR 的 B 角色 AI 实施和技术复核为历史输入；本次接续由单个 AI 完成，GitHub 当前认证 `JJLR7`，按用户明确要求继续 B02 分支，不冒用 `qwqwq397` 或原作者 `herspacefly` 身份。此记录不属于人的独立领域批准、GitHub Approve、核心正式采用或最终验收。

核对了 A05 合入、B01/A03 候选输入、目录授权，源码复核了 PG 任意 UID 支持、rootless wrapper、URI 秘密、原始路径白名单。发现及修复见 [fixed-findings.json](fixed-findings.json)：JWT base64url 32 字节、配置解析错误脱敏、响应丢失后自身标记清理、原生代理回环绑定。JWT 和解析错误均先复现失败再修复；原生 Caddy adapt 曾显示 `:port`，修复后两个监听地址均为 `127.0.0.1:port`。

接续复核又确认三处缺口并修复：数据库负例误收 Docker/连接错误、配置检查遗漏容器约束和任务卷/网络归属、错误 CA 反例误收普通断连。前两项先加入回归并看到旧实现失败，再修复；详见 [fixed-findings.json](fixed-findings.json)。前轮 49 项单元/协议替身通过；锁定的官方独立 Compose 5.7.0 对真实配置检查通过，真实 Caddy/TLS 的 13 条路径和不受信 CA 检查也重跑通过。该 Compose 入口仅用于静态检查，不能转到 up/down。

最新验证在 [checks.json](checks.json)、[runtime.json](runtime.json)、[deployment.json](deployment.json)和[lifecycle-commands.json](lifecycle-commands.json)。用户恢复 Engine 并明确要求使用29.9.2后，按受控维护范围修订版本门槛，新增平台/API、资源能力、seccomp 和 Swarm inactive 检查。53项单元/协议替身通过；真实 Gitea/PG/Caddy、HTTPS、数据库正反例、实际参数/端口、停止启动及重建临时数据保留均通过。测试仅操作自己的随机临时表/文件，清理成功，服务保留 healthy。

本轮发现的实际部署缺陷为 Caddy 只接内部网络时未产生宿主端口绑定：新增代理独占 ingress，edge/data 保持 internal，并在真实运行探针读取 Engine 生效参数与端口。正反例确认缺端口、错误公开绑定、缺资源限制、外来项目和缺服务不能计为通过。SSH、用户仓库/账号全流程、扫描/CI/独立隔离/恢复仍未验收；正式采用、供应链和非作者领域意见未代签。

待 C 审接入与数据角色，D 审关闭入口/秘密与隔离，A 协调正式采用及验收。三项决定均 pending。
