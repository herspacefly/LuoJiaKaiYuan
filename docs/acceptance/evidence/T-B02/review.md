# T-B02 AI 技术复核记录

日期：2026-11-09，Asia/Shanghai。原 PR 的 B 角色 AI 实施和技术复核为历史输入；本次接续由单个 AI 完成，GitHub 当前认证 `JJLR7`，按用户明确要求继续 B02 分支，不冒用 `qwqwq397` 或原作者 `herspacefly` 身份。此记录不属于人的独立领域批准、GitHub Approve、核心正式采用或最终验收。

核对了 A05 合入、B01/A03 候选输入、目录授权，源码复核了 PG 任意 UID 支持、rootless wrapper、URI 秘密、原始路径白名单。发现及修复见 [fixed-findings.json](fixed-findings.json)：JWT base64url 32 字节、配置解析错误脱敏、响应丢失后自身标记清理、原生代理回环绑定。JWT 和解析错误均先复现失败再修复；原生 Caddy adapt 曾显示 `:port`，修复后两个监听地址均为 `127.0.0.1:port`。

接续复核又确认三处缺口并修复：数据库负例误收 Docker/连接错误、配置检查遗漏容器约束和任务卷/网络归属、错误 CA 反例误收普通断连。前两项先加入回归并看到旧实现失败，再修复；详见 [fixed-findings.json](fixed-findings.json)。前轮 49 项单元/协议替身通过；锁定的官方独立 Compose 5.7.0 对真实配置检查通过，真实 Caddy/TLS 的 13 条路径和不受信 CA 检查也重跑通过。该 Compose 入口仅用于静态检查，不能转到 up/down。

最新验证在 [checks.json](checks.json)、[runtime.json](runtime.json)、[deployment.json](deployment.json)、[onboarding.json](onboarding.json)、[session.json](session.json)、[ssh.json](ssh.json)及供应链证据。77项单元/协议替身、27条原生代理路径/来源反例通过。真实平台重建后数据库/卷临时数据保留并清理；账号、Token、journal字节保持，真实身份仍可认证。新增只重建Caddy的reload-proxy，避免绑定文件变更被普通up遗漏。

本轮原生登录调查发现两个容易误判的点：Gitea登录原生允许任意来源，且自身份API不用网页Cookie认证。代理限制精确同源登录与同源Fetch Metadata退出；会话探针直接检查对应用户的原生页面和退出后旧Cookie重放，不以API401冒充退出成功。真实跨站/错误密码/正常登录/旧会话失效均通过，没有开放仓库写路径。

SSH探针校验独立项目、网络、卷、秘密和回环端口，固定本次容器服务端公钥；Docker断连不能算错误密钥拒绝。首次主机公钥文件名错误时失败并清理，按官方运行文件修正后通过3个真实用例，主实例不开放SSH。

供应链材料按实际部署ELF和包数据库读取，Go仅做构建信息/模块下载；许可压缩包只读取文本，不解压执行。332模块均有h1绑定材料。PG/Caddy的SBOM/Provenance位于index-attached manifest，逐层核对摘要和subject；Gitea查询限制和缺发布者SBOM保留。Caddy Sigstore归档签名与部署二进制匹配，错误发布者/篡改的明确验签诊断被验证；网络错误不能算反例成功。完整OCI可信发布者签名仍未建立，组件清单/许可材料不写成漏洞或法律结论。

本轮只有实施AI的技术自查，不是人的独立批准。A协调正式采用、C审身份/业务库、D审来源限制/秘密/清理等边界；各项仍pending。签名材料、真实第二端与后续任务边界见 [本机完成清单](local-completion.md)。
