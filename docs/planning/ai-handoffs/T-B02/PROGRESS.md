# T-B02 执行记录

1. 目标：受控核心平台的 Compose、凭据、TLS/SSH/URL、持久化与可执行维护入口。
2. 基线：`bb40e0a3d0901c5b7aa46bf2a73186191a0a8b0b`，干净独立工作区，任务分支 `codex/T-B02-qwqwq397-controlled-platform`。
3. origin fetch/push 已核对唯一协作库；远端默认分支 `ZhiXieYunShu(Zhang)`。
4. A05 文档 Done、PR #11 合入，可开始本地受控实施；核心正式采用与独立评审不代签。
5. 顺序：官方候选/摘要 → 配置/凭据与关闭入口 → 静态/合成反例 → 可行的真实启动/持久化 → PR/交接。
6. 写入只限 infra/platform、B 开发说明及本任务证据/交接，不改 C/D 契约、A 公共任务表。
7. 当前用户恢复现有Desktop/WSL并明确要求Engine29.9.2继续；已核实API1.56/Compose5.6.1并完成本机真实维护部署，不升级Desktop。
8. 风险：候选镜像/摘要可能无法核验；无独立执行区，不运行扫描/CI/上传代码；不公开平台写入。

## 输入与现场

- 阅读用户要求的 14 份必读材料及 handoff Schema；B01/A03/A05 为设计与前置来源，不继承运行结论。
- 原 PR 认证为 `herspacefly`；本轮 GitHub/gh 实查为 `JJLR7`，提交按当前账号使用 `JJLR7 (via Codex)` 和官方 noreply 邮箱，只对本次 commit 注入身份，不改共享 Git 配置或冒用 B 成员。
- fetch 后远端 HEAD 仍为开发基线；未修改远端配置/保护/权限。

## 初版实施与验证（历史）

- 新增三服务 Compose、Gitea/Caddy/PG 模板、官方 index/amd64 锁、六项独立随机秘密初始化及维护/运行探针；秘密仅在忽略目录，未输出真实值。
- 实跑官方 registry 查询 3/3 匹配；`manage.py init/check` 通过，重复初始化/坏权限/镜像漂移等由合成反例验证。
- 本地单元/协议替身：40 tests 通过；发现并修复 JWT 格式、配置错误脱敏、自有标记失败清理。源与结果见 T-B02 evidence。
- 原生 Caddy 2.11.9 官方发布包 SHA512 与二进制 SHA256 已校验；真实配置/TLS、13 条合成上游路径和错误 CA 拒绝通过。复核发现原生站点默认通配监听，已改回环 default_bind 并在运行前检查适配后的两个监听地址。
- `manage.py up` 退出 1，实际 Engine 补丁不足；`verify_runtime.py` 记录 BLOCKED。未创建 Gitea/PG 容器、账号或仓库，真实部署/数据库隔离/持久化/SSH 正例 NOT_RUN。
- `stop/down/status` 针对本次空项目实跑退出 0，不当作真实启停通过。测试只关闭自身原生进程，未停无关进程/删除数据。
- 已同步开发指南及平台手册；根入口/公共提示词/infra 父入口的旧状态只提供 coordination.patch，`git apply --check --unidiff-zero` 通过，未越界修改。
- 非作者 AI 做技术复核并修复发现，不是 A/B/C/D 独立领域批准；正式采用、签名/SBOM、真实运行与独立评审待补，不标 Done。

## 前轮接续与版本复核（历史）

- 用户明确要求接续 `codex/T-B02-qwqwq397-controlled-platform` 并至少检查 PR #15。保留原工作区 D03 分支及其 `docs/governance/workflow.md` 未提交改动，在独立 B02 worktree 工作。
- PR 起点 `60c4821`：open / Draft / 未合并；reviews、inline threads、combined statuses 和 workflow runs 查询为空，未声称 CI 已通过。origin 和远端默认分支重新核对一致。
- 先加入回归，实际复现旧实现误收数据库/Docker 故障及遗漏容器限制的失败；修复后 49 项单元/协议替身通过。数据库负例要求匹配目标的真实 PostgreSQL 拒绝诊断；CA 负例要求证书验证错误。任务卷/网络归属、非 root、只读根、权限与资源限制均加入静态校验。
- 锁定官方独立 Compose5.7.0 到忽略目录，仅开放 `check --standalone-compose`；真实配置和秘密/关闭入口检查通过，没有第二套 Engine 或启动旁路。原生 Caddy/TLS、13条路径和不受信CA重跑通过。
- 官方镜像重查：Windows Desktop CLI 对 Gitea 成功、Docker Hub 失败；官方 Registry HTTPS API 对 PG/Caddy 成功、Gitea 返回403。按成功的官方路径核对三项 index/amd64 摘要和 gzip 层，保留失败记录；没有切第三方镜像站或关闭TLS。签名/SBOM审核仍未通过。
- 用户追问最低版本后复核代码、候选来源和官方补丁：没有29.9.3功能最低要求证据，先前“必须升级”的转述过度。当前仅保留候选安全拦截并修正提示；按真实宿主状态审补丁适用性，不能把兼容分析当安全通过。
- 当前 WSL Docker/Engine 不可达；`up` 和 `verify_runtime.py` 非零拒绝，无平台容器/测试数据。真实Gitea/PG/SSH/持久化仍NOT_RUN；恢复现有Engine后先查真实版本，不先要求升级。
- 本轮验证源码为 `23427e6ee2098e674e69fc2bf82e6a73270626f7`；后续交接记录提交只同步此 SHA/当前状态，不递归追逐自身 SHA。

## 2026-11-09 本机收尾执行范围

1. 完成可独立进行的签名发布方式核对、镜像包/依赖/许可材料收集，不把缺失上游材料或未签名证明写成验真通过。
2. 补受控实例的幂等账号初始化、独立凭据文件与 C/D 接入清单；不开放正式写入口或外发平台管理秘密。
3. 使用独立临时 Gitea/PG 实例验证 SSH 传输、身份与错误密钥拒绝，证明与后续仓库写链路的边界；不动正式平台配置/卷，不运行仓库代码。
4. 为新增脚本补成功、拒绝、幂等与清理测试，复验正式平台；所有暂存/推送仍限定本任务分支/PR #15。
5. 独立领域决定、真实跨机可达性及无法取得的上游签名/完整材料分别写明解除条件，不再统一写成“等别人验收”。

## 前轮真实部署与修复（历史）

- 用户明确要求直接在Ubuntu的Engine29.9.2继续；实查CLI/Server29.9.2、API1.56、Compose5.6.1、containerd2.4.2/runc1.5.2，Swarm inactive，CPU/内存/PID/seccomp能力可用。按用户授权将候选版本拦截改为稳定Engine≥29.9.2与能力检查，保留关闭入口/最小权限/固定镜像，不扩大为生产或不可信作业。
- 官方三镜像正常pull。首轮up三个容器都healthy，但宿主HTTPS失败；Engine实际8443绑定为空。修复为代理独占ingress bridge，Gitea/PG仍只用internal edge/data；实际生效端口仅127.0.0.1:8443。新增运行参数/端口探针及有意义的错误配置反例；53项单元/协议替身通过。
- 真正执行HTTPS证书/版本/健康、错误CA、关闭路径；数据库业务账号登录、跨库拒绝及错误密码拒绝均通过。down/up后随机DB行和Gitea卷文件保留，随后仅清理自己的标记。另实跑stop/up，停止期间verify必须失败，重启恢复通过；未清卷或删除真实数据。
- 当前三个服务保留healthy，维护URL为https://localhost:8443/。实际Gitea28.3.0、PostgreSQL17.11、Caddy2.11.9，版本、网络、权限/资源、端口与数据盘观察见deployment.json。没有生成或外发用户代码、平台账号/Token、扫描/模型任务。
- B维护的infra父入口和开发指南同步真实状态；A的根入口/公共提示词仅更新coordination.patch，未越界应用。原D03工作区及workflow.md已有改动保留。
- 当前真实部署的验证源码为 `0c156f24606467d0f32e57ba2ad06d01d7369d3b`；交接记录提交仅更新源码/状态，不递归追逐记录自身 SHA。
- 本机运行技术阻塞已解除；SSH正向、用户仓库、跨机角色接入、供应链和独立领域验收未完成，仍保持Draft与分层true/false/false，不自批自合。

## 早期远端交付（历史）

- 已检查代码提交：`65eafe434677acdffdf623390e84a10144f7311c`，Conventional Commit；仅本任务 28 个文件。
- 推送前 fetch、origin fetch/push、远端默认分支及完整待推范围均重新核对；基线仍为 `bb40e0a`。
- 已正常推送 `codex/T-B02-qwqwq397-controlled-platform`；真实 Draft PR [#15](https://github.com/herspacefly/LuoJiaKaiYuan/pull/15)，显式目标 `herspacefly/LuoJiaKaiYuan` / `ZhiXieYunShu(Zhang)`，未自批自合。
- 分层就绪 `implementation_ready=true / integration_ready=false / acceptance_ready=false`；仅交已验证的独立部分，T-B02 未 Done。
- 本次交接记录提交只补 source SHA/PR/真实状态，不修改已检查平台代码，不为包含记录自身无限提交。

## 2026-11-09 当前实现与真实结果

- 现场复查 PR #15：open/Draft/未合并，原head0e49d87；继续原分支，认证JJLR7，不代签B成员或独立领域批准。原D03工作副本/workflow改动保留。
- 新增正式CLI幂等账号初始化与独立私有文件：运维账号、C/D非管理员受限账号、仅read:user Token。匿名/错误Token401，两个正确身份200；正式平台down/up后账号ID/凭据与journal字节不变，Token仍有效。
- 只增加精确自身份读、同源登录POST与带浏览器同源Fetch Metadata的原生退出GET。真实错误密码/跨站登录退出被拒，正确账号登录，退出后旧Cookie失效。复核原生路由后纠正隐藏CSRF字段/API Cookie假设；不修改上游核心、不把API401当网页登录失效证据。主实例SSH/仓库写入口继续关闭。
- 独立随机临时Gitea/PG项目完成SSH正确密钥用户成功且无shell、错误客户端密钥与错误服务端公钥拒绝；固定known_hosts，未关闭验证，临时项目已自行清理。仅传输/鉴权，不冒充仓库clone/push。
- 只读采集Gitea457/PG144/Caddy179组件、332唯一Go模块许可、Gitea内嵌410节notice；公开模块sumdb+h1绑定。PG/Caddy从锁定index获得SBOM/Provenance并验descriptor/blob/subject，修正先前只查平台manifest的遗漏。Gitea发布者SBOM未返回；源码tag与二进制vcs.revision匹配不等于构建完全相同。
- 官方Cosign3.1.4和Go1.27.3工具摘要已锁，忽略目录保留；不执行仓库/模块源码。Caddy官方归档发布者/issuer/透明日志通过，部署二进制匹配，错误身份和篡改明确拒绝；不能扩大为OCI/OS层签名。完整OCI可信发布者链仍BLOCKED，采集PASS与采用验收分开。
- 新增失败证据覆盖保护、账号幂等/响应丢失/秘密边界、SSH归属/失败清理、签名诊断及会话断言；77项单元/协议替身。真实平台重建/数据库正反例/临时数据保留重跑通过；实际清单刷新，服务保留healthy。
- B所属手册/接入/开发说明、证据/交接已同步；A公共入口仍只给coordination.patch。剩余上游材料、独立决定、第二端条件及下游任务分别列在local-completion.md/BLOCKED.md；不标整个B02 Done。

## 当前远端交付准备

- 本轮实现提交0b09cd9；现场发现默认分支新增已合入D03交付，按规则用merge同步到本任务分支，merge源码SHA为 `ed9185bc1f284874f89a4ab823ea9c2238f55d47`，当前集成基线 `fda98fab2c9e5d2079cd425c65bc5635c7749e4b`。没有夹带D03未合入改动，未改原工作副本。
- 合并无冲突且未改B02实现文件；复验77项单元/协议替身、Compose静态、差异、协调补丁、Schema和本任务链接。运行证据按实际文件哈希对应，不因纯文档/已合入无关样例同步重复启动平台。
- 交付通道为原分支正常推送及Draft PR #15更新；不自批自合。交接source_commit指向已检查的merge源码，本记录提交不递归追逐自身SHA。

## 2026-11-09 最终复核与结项

- 从PR最新e54a793在独立工作树接续，保留原工作副本未提交草稿；没有覆盖他人补充。当前认证herspacefly。
- 原作者已补主要运行、身份、会话、SSH、供应链材料；本轮独立复核发现实际Mounts及卷/网络ownership检查缺覆盖，先用外部host bind反例复现失败，再修复。
- 本轮81项单元/协议替身、真实TLS/DB拒绝/资源/实际挂载归属、stop期间失败与恢复、down/up数据/账号保留、原生会话、临时SSH双密钥、27路径原生代理及Caddy签名正反例均PASS。
- 被检查代码与决定提交：`f73cc879755ca3f502771d3b188ecd710b6e4693`。非作者AI平台/安全技术评审通过；不是人类C/D批准，亦不将历史报告当本次重跑。
- 用户明确授权完成B02、自主合并并清理本任务无用对象；采用范围/限制在ADR-0003。完整OCI可信发布者、跨机与后续功能未被转绿，不再把未写入B02的额外条件无限扩大。
- B02记Done，三层就绪仅覆盖受控本机本任务；合并及精确清理完成后在本节后续记录，不预先宣称远程已合入/删除。

## 合入与清理实况（2026-11-09）

- PR #15已按明确授权Squash合入默认分支，合入SHA `e5da6e336e12cc5843262e6b4684f71ec335c1cc`；PR head `dadecf2d6266cfa6f7a95b5089752882e3f48276`与合入树完全一致。没有改远程保护/权限或合并其他任务。
- 运行配置已从临时树迁回当前主工作副本；同一任务卷/账号/密钥保留，私有凭据/journal字节不变。主副本重新启动与HTTPS、实际挂载/卷/网络、只读身份和原生会话复核通过，三服务healthy。
- 精确删除已合并远程B02任务分支、旧本地B02分支60c4821及其缓存；删除本次临时工作树/tmp/luojia-b02-finish-20261109和已预览的无用原生代理临时目录。
- 原主副本6项未提交旧草稿和5个未跟踪废稿先逐字节归档核对后清理；保留忽略目录.local/b02-recovery-20261109中的源草稿/原私有配置备份和通过git bundle verify的历史bundle，保证可恢复。
- MVP、默认分支、B04/C02/C07远端分支、PR16/C02工作树及其他成员工作均保留；正式证据与全部平台数据卷未删除。实际清理对象及最终运行检查见closeout.json。
