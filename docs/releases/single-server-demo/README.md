# 单服务器受限演示交接包（T-A08）

日期：2026-11-24（首版 2026-11-19），Asia/Shanghai。当前交付为**可审查的发布准备包**，`implementation_ready=true`；D07 审计尚未交付，本任务真实复现及独立评审未运行，`integration_ready=false / acceptance_ready=false`，AC-RELEASE 为 BLOCKED。没有打版本标签、公开发布或执行生产操作；当前不满足发布条件。

只覆盖核心平台与专用 CI 容器共机、每作业新容器/工作区并销毁、固定受审无害仓库/提交/工作流。完整产品仍以全面复刻 GitHub 为目标；本包不等于完整产品或生产验收。

## 接手顺序与精确版本

先读本页 → [版本与配置清单](package.json) → [复现及维护步骤](reproduce.md) → [本任务检查/未运行项](../../acceptance/evidence/T-A08/README.md) → [三份交接](../../planning/ai-handoffs/T-A08/handoff.json)。部署唯一入口仍是 [B07 手册](../../../infra/operations.md)，不复制第二套 Compose 或安装路线。

代码候选固定为 `f9687c07d33d025226bf679195805822bf4810c9`，Git tree 为 `f47fd6024b9b80b241ec3526b0f28d62f0ae02ee`，来自协作库默认分支 `ZhiXieYunShu(Zhang)`。该提交在 B07 PR #36、C08 PR #35/#37 之上包含已合并的 T-A07 PR #40、T-C06 PR #38、T-D09 PR #41 运行修复（C04/C09 表单与 JSON 边界、B08 `--d08-root` 校验、C08 stale-ref 反例、CI 隔离观测等 53 个运行文件）。原候选 `feaad04…` 已被取代；33 份原绑定摘要逐一核对未变，新增 A07/C06/D09 交接与 C06 锁共 37 份。T-A08 只增加交接资料与检查器；任务分支与 PR、被测 T-A08 源码另见 handoff，不把代码候选称作服务器已部署版本。

在已有 T-A08 分支/PR 的个人副本中运行：

```bash
git remote -v
git status --short --branch
git rev-parse f9687c07d33d025226bf679195805822bf4810c9^{tree}
python3 docs/acceptance/evidence/T-A08/check_package.py
python3 scripts/tb07_preflight.py check --level local
python3 docs/acceptance/evidence/T-A08/check_package.py --require-prerequisites
```

检查器不安装依赖、不读取秘密、不连接服务器或 Docker。默认退出 0 仅表示准备资料一致；严格模式目前应退出 3，原因是 D07 缺失。即使将来返回 0，也只证明源码/元数据条件，原始报告的真实性、时效、覆盖和非作者评审仍须人工核验，不能当作 AC-RELEASE 通过。

| 组件/配置 | 精确来源与当前边界 |
| --- | --- |
| 核心平台 | Gitea 28.3.0 rootless、PostgreSQL 17.11 bookworm、Caddy 2.11.9；linux/amd64 摘要见 [镜像锁](../../../infra/platform/images.lock.json)，本包绑定原始字节 |
| 平台地址/数据 | `https://localhost:8443/`，仅 `127.0.0.1:8443`；Gitea/PG 无宿主端口；五持久卷由 B07 管理，主实例写入口/Actions 不常驻开放 |
| CI | 官方 Runner 6.0.0，二进制 SHA-256 `62ecab223535968ba3fa46cf32f8f50279f0664ba14c6d3848c2f02210f9828e`；PyYAML 6.0.3 按 [锁](../../../infra/runner/controller-dependency.lock.json)注入可信控制面 |
| 执行区 | [isolation-policy.json](../../../infra/runner/isolation-policy.json)，`tb04-shared-demo-v2`；专用 daemon、UID 65532、只读根、断网、无 socket/平台卷/凭据；[现行网络维护](../../../infra/runner/runtime-network.md) |
| 密钥扫描 | Gitleaks 8.30.1，`d08-secret-v1` 固定七规则；[规则锁](../../../services/scanner/luojia_scanner/profiles/profile.lock.json)与 [D08 实测](../../acceptance/evidence/T-D08/README.md)；状态字段可能保留早期设计值，不凭字段推断现役启用 |
| SAST/SCA/恶意包 | Semgrep CE 1.184.0 与七条原创规则，`d05-profile-v1`；SCA 实现为项目解析器及 OSV 数据匹配，恶意包用独立 OpenSSF 数据，不能把 W1 候选 OSV-Scanner 2.7.0 写成已安装工具；[实际支持及双源接口](../../../services/scanner/SUPPLY.md) |
| 集成/举报 | C03 OAuth、C04 持久队列、C08 候选门禁、C09 `c09-moderation-v1`；依赖各服务锁文件和当前契约；有一次性实测，不代表现役长期启用 |
| 升级/回退 | B07 固定 28.3.0 → 28.4.0 隔离恢复副本，再以同一旧 checkpoint 恢复另一空白 28.3.0 副本；[候选锁](../../../infra/platform/b07-upgrade-lock.json)，现役锁仍为 28.3.0 |

所有精确镜像引用、关键配置/锁/样例/前序交接共 37 份的 SHA-256 在 package.json 中；运行目录 `apps/infra/scripts/services/tests` 的全部已跟踪文件、删除/权限变化及非忽略新增文件必须与候选一致。秘密及机器状态通过原有忽略规则注入，不进入清单。

## 样例准入与支持范围

CI 唯一受审材料为当前候选中的 [actions_samples.py](../../../infra/runner/actions_samples.py)、[生成/校验器](../../../infra/runner/actions_suite.py)和 `infra/runner/fixtures/` 四份固定工作流。执行时由套件创建临时库并生成确切 head/workflow SHA，再由受信控制面核验 repo ID、实例、触发者、head、workflow 来源/字节、规范化 payload、镜像及策略。报告必须收齐这些值；新创建库的提交不能预先填成一个通用固定 SHA。改一字节都须重新评审和准入。

[A06 清单](../../acceptance/evidence/T-A06/approved-fixtures.json)是历史轮次绑定，[D04 源码清单](../../acceptance/evidence/T-D04/source-manifest.json)及其[真实报告](../../acceptance/evidence/T-D04/real-results.json)反映后续取消/回收修复。不得用 A06 旧摘要授权当前服务器导出，也不得把本包自行算出的摘要当非作者批准。新复现前由 B/D 对照本包、实际导出与批准记录确认同一字节。

扫描只支持已公布 profile：secret 限 SHA-1 对象、受控文本及七类规则；SAST 限 `.py/.js/.jsx/.ts/.tsx` 的七个模式；npm 限 package-lock v2/v3 精确公共来源完整库存，PyPI 限声明完整依赖的固定版本 requirements。未知语言、非完整清单、私有/URL/范围依赖和超预算均显示缺覆盖，不记清洁。普通 blob 的 100 MiB 大小关不覆盖扫描器更严格的 1 MiB 单对象等预算。

官方漏洞和恶意包快照须分别验真，48 小时到点失效；报告 24 小时，候选/策略/规则变化立即失效。历史 PASS 用于追溯实施，不能在今天或下一次演示签发许可；不得复制文件或改时间为旧情报续期。刷新只走 D05 获准公开坐标更新器，私有信息不外发。

## 证据与真实未完成项

| 范围 | 本次状态 | 来源/解除条件 |
| --- | --- | --- |
| B07 部署、维护、升级回退 | 既有受限 PASS，本次只读核对 | [当前验收](../../acceptance/evidence/T-B07/acceptance.json)，源码 `6e4399b2b74183b316da6a9b9c9d9b0c4129904d`，PR #36 已集成；其人类演练仍未运行 |
| D07 全部 P0/安全专项审计 | BLOCKED | 仍无交接（backlog 为 Planned）。其前序 A07/B06/C06/D09 已于 2026-11-19～24 合并并标 Done，D07 可以开工；D 提供逐项真实证据、缺口、支持/情报版本与独立评审。本任务不代做 D07 |
| T-A08 空白环境、成功/故意失败、销毁、恢复与升级后复验 | NOT_RUN | 两项前置就绪后，另一成员按 reproduce.md 执行；保留执行和清理各自结果 |
| T-A08 独立评审、A 的范围结论 | NOT_RUN | 非作者审阅确切 T-A08 SHA 和新复现证据；A 核对 AC-RELEASE。作者不能代签 |

当前 P1：C05 增强查询、D06 商业 API 辅助评审、D10 自动依赖更新均未交付；无模型配置、发送范围或预算，不发生模型调用。IDE 补全/Agent 等仍在后续产品阶段。

B06 当前恢复拒绝含 C04 持久状态的备份，故本包恢复演练限其已交付核心平台范围，不宣称整个组合服务可恢复；扩展恢复所涉 P0 覆盖由 D07 明确，不以绕开检查实现全平台通过。原生 job Token 曾可写 status/refs，固定作业不注入该 Token；不得开放任意 workflow。主平台默认仍维护，未覆盖入口保持关闭。

生产、任意上传代码、危险/逃逸实验、额外部署版本及完整 GitHub 功能均不在本轮验收结论中；不列为本轮演示待办。仓库整体许可尚未选择，不将局部原创规则 MIT 或上游许可当作本仓库许可。
