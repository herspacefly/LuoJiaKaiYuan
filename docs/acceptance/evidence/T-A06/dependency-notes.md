# T-A06 前置接收核验

2026-11-15（Asia/Shanghai），非作者任务 agent `dependency_audit` 只读检查仓库与 GitHub PR 元数据。此处是基线 ef56f01 的开工依赖接收快照；之后 T-A06 的 B/D 修复及当前源码以最终 review/acceptance 的精确绑定为准，不能把此处旧任务摘要当作修改后字节证明。T-A06 当次运行结果另存，不能把历史 PASS 复制为当次实测。机器清单见 [dependencies.json](dependencies.json)：六项正式前置与两项展示输入均已合并，83 份真实运行相关文件与已保存证据摘要相符。没有检查服务器当前运行态，也没有执行真实服务或作业。

| 输入 | 被检查源码 / 合并提交 | 已有真实范围与接收结论 |
| --- | --- | --- |
| B03，PR #17 | `eb4fac9d89a5c31fabd1b2302c872dff98958e0d` / `4fcb0a544f7a42fdff200fbfa97e2a44c63c6ffa` | 15项真实核心协作、HTTPS/SSH、组织/团队、Issue/PR、签名Squash、原生保护及撤权。完整接收/可信合并另验。 |
| B04，PR #18 | `05d7d015f3307299c56012d62d7e90a59d069310` / `80970084118130150f50580d9293869d29450960` | 共机专用Docker/containerd、固定无害探针、限额、取消/超时/销毁及启动回收；已有真实非作者AI复核。旧PR #16不再作为当前前置。 |
| C02，PR #12 | `9229a63ad59867062eb97bb3b3e7660e73ef77e1` / `926d792bfca00aa582b814caaef80d46e6059e66` | 真实独立临时Gitea API/TLS/分页/scope/撤Token。故障限流经过明确测试代理，不是原平台生产限流。 |
| C03，PR #23 | `d9b64a89021c082f5f07b4ac2766a711608ae017` / `99be61d609424a912bdae9eeb6ac321f95344c2b` | 53项真实OAuth/PKCE、会话、逐请求ACL、撤权/原Token撤销及依赖故障。无常驻服务，复跑要重建专属临时DB/HTTPS环境。 |
| D02，PR #20 | `6bedf6ca4b189c6d34d6559305ed09142b988380` / `5b05738c4b30787527c6ac5396ae6e73ba839432` | 174项真实五角色ACL，独立AI复核及用户专项结项授权。旧PR正文仍写Draft/待评审；当前GitHub已合并，仓库closeout/handoff已记录Done。不把旧正文恢复为当前阻塞。 |
| C07，PR #14 | `a72990945b9311238037a76e199edf5561ff6b7a` / `00473eb517547bca39853814cc88ec64bdd9e5fd` | 固定无害能力实验完成；同名success可伪造、pre-receive先读后写存在真实引用竞态。完整可信合并仍NO_GO。 |
| B05，PR #22，仅CI展示输入 | `78068bc6e74f6305e04330055302fc5534b83478` / `2b974e89f6dcbdda5ac2888ef45d346ff9f01264` | 6个固定Actions执行与2个执行前拒绝，排队/离线、日志/SHA、成功/故意失败/取消/超时/清理失败及身份撤销。可信luojia/ci未签发，不新增为M2正式前置。 |
| D08，PR #21，仅扫描展示输入 | `31d691fcd2a1ab291eca2358128ad89be015a7a0` / `83ee87a96cd8fd9efdddcfee43f690e5c6212e70` | 74条固定无害secret历史扫描执行；受审运行源码仍18051ca，运行相关字节与修复提交一致的记录见D08 review。没有接到正式receive/merge，不推导完整扫描通过。 |

各前置的作者自检、非作者AI复核、人工未签署及专项流程例外均原样保存在JSON的reviews/review_provenance。旧任务的合并/结项授权不能扩大为T-A06自批自合；T-A06仍需本任务真实检查与独立评审。

## 当次运行前还要核对的环境

- 核心可复用 [B03探针](../../../../infra/platform/verify_collaboration.py)、[C02真实验证](../../../../services/integration/luojia_gitea/verify_real.py)、[D02权限驱动](../../../../tests/integration/permissions/run.py) 和 [C03真实验证](../../../../services/integration/c03/verify_real.py)。它们自行创建临时身份/库并精确销毁，不接收原平台管理员凭据；保留原报告与本次报告分别归档。顺序运行不同临时实例只能称分项复验，不能称同一实例端到端联调。
- C02使用账号所有者准备并撤销临时初始化Token；正式客户端只接收最小read:user/read:repository/read:issue或对应repository写scope。C03使用confidential OAuth应用、只读用户/仓库scope、独立integration库及私有session目录。真实凭据仅在本次被忽略目录/内存注入，不输出或提交。
- C03真实验证在Linux宿主连接自有临时内部DB网桥。此前WSL/Docker Desktop无法直连该内部DB网络；这不是认证成功或权限拒绝，不能忽略。应使用可达的真实受控Linux环境，并安装 [C03哈希锁](../../../../services/integration/c03/requirements.lock)。
- 服务器访问按 [约定](../../../governance/server-access.md) 使用Workbench。已有受控平台project为`luojia-b02-28e4378a`，HTTPS为服务器`127.0.0.1:8443`，公开CA位置`/opt/luojia/b04-platform/.local/ca.crt`；凭据目录只记录注入位置`/opt/luojia/b04-platform/.local/secrets`。不得把开发机localhost当服务器实例，也不向job分发该目录。
- CI复跑使用 [B05操作说明](../../../../infra/runner/actions.md) 的`/opt/luojia/b05-demo/.local/venv/bin/python .../actions_suite.py --report <本次报告>`，运行前检查现役源码/工作流/工具锁与B04专用daemon身份、健康、余量、暂停和残留。临时Gitea/Runner本次重建并撤销，原平台Actions/用户写入口保持关闭。原平台管理socket仅在受审操作者控制面，不进入job。
- B04现役专用daemon原ID为`8c298ed1-2c1c-4681-80df-0564c5a3e3ad`，socket为`unix:///run/luojia-b04/docker.sock`；需要当次实物复核，不能只信历史ID。源码、策略或固定输入变化须重审并重新绑定，不能由T-A06静态依赖清单自动放行。

## 必须保留的未运行与阶段边界

本任务只对AC-CORE/AUTH/API/CI实际覆盖分项给结论。C07的固定故障注入不是扫描器通过；B03配置回读不是可信结果来源证明；B05原生绿勾不是合并许可。C08未完成时，可信来源/候选head/base/tree/策略/nonce/最终ref联合授权与完整合并门禁不宣传通过。D04完整作业身份/fork/残留回归、C04任务/历史报告和C06跨服务授权归对应后续任务。

当次未运行或未接线的secret、SAST、SCA、恶意包、AI分别显示`NOT_RUN`；即便展示D08历史真实secret报告，也须注明历史输入/日期/精确SHA和未接CI，不能把其余能力一起标绿。AI仍需供应商/预算/外发范围明确，未配置不阻塞本轮P0演示。

`security-cases.md`及`code-security-plan.md`的“全部NOT_RUN/尚无部署”是早期设计快照，和现有专项实测有文字时差；此审计未修改其他维护者文件。应以各项现役交接和原始证据逐项核对，不把早期概述当作新增阻塞，也不据此把43项安全用例全部改成PASS。架构中的独立节点/VM为完整产品背景，当前提示词与架构现役说明均限定单服务器演示，不列第二后端或危险实验为本轮待办。
