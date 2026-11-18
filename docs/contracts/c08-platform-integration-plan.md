# C08 实施与联调接口

C08 已实现候选审批台账、私有 C04 报告入口、本地签名 Git 事务和 Gitea 记录回读。负责人于 2026-11-18 批准七条原创规则及对应 profile 后，原候选精确重扫的 SAST/SCA 均为 `pass`；另建一次性真实 Gitea PR 的四类实际报告经 PostgreSQL/mTLS 进入同一 C08 门禁账本，许可消费、目标更新及 Gitea 合并记录回读通过。现役 B08 继续关闭 Gitea 最终合并，服务器隔离 staging 的普通/管理员写入入口、恢复重同步、一次性许可与结果未知处理现已完成 305 项验证，`platform_atomic_control_verified=true` 仅覆盖该 staging 配置。本轮固定受审 staging 已按 AI 技术审查结项，见[当前结项范围](../acceptance/evidence/T-C08/final/review.md)；现役生产平台未修改，生产部署和相应验收另行实施。[四类报告实测](../acceptance/evidence/T-C08/profile-approved-index.json)

## C04 派发与报告契约

C08 私有控制器和 C04 监听器使用同一个 `c08.app:create_app` 应用工厂及 integration 数据库。浏览器和 worker 看不到注册、派发绑定、报告采集、许可签发和消费入口。

1. 受信控制器从 Gitea 读取普通同库 PR，确定作者和 head/base。平台生成受审签名候选与完整输入清单。调用 `Service.register(binding)` 取得含代次的候选编号。
2. C08 从已登记候选生成 C04 的 `Task.binding`，绑定 instance/repo/PR/head/base/tree 和当前 C04 私有 profile 集合的摘要。C04 私有 profile 保留 `input_digest` 和四项工具控制摘要，并加入下表字段。供各控制器使用的输入字节由各自 profile 的 `input_digest` 固定。
3. 在 C08 应用的私有控制面调用 `c08.native.dispatch(service, candidate_id, kind, profile)`，或者由本地操作员调用 `flask --app c08.app:create_app dispatch-c08 <candidate> <kind> <profile>`。派发和绑定在同一个事务中提交。C08 的 C04 工作监听器在领取和后续租约操作时校验当前 PR 与任务绑定，只有登记的 worker 指纹能领取。同一任务重试派发幂等。替换任务必须有更晚的创建秒，且会清除当前有效结果、使旧许可失效。
4. 控制器从原生受审工具取得结果，完成 C04 RuntimeProof、租约对账、容器销毁和 C04 报告持久化，再使用原 `RuntimeProof` 调用 `c08.native.collect_assigned(service, candidate_id, report_id, proof)`。C08 回读同一 Gitea PR，核对报告、任务、容器和 worker。后续使用时复核目前的任务绑定、worker 撤权、报告有效期和当前 Gitea PR。

| 私有 `Task.plan.c08_assignment` 字段 | 要求 |
| --- | --- |
| `version` | `c08-c04-v1` |
| `candidate` | C08 候选编号，绑定完整候选、策略和代次 |
| `producer` | 对应 C08 kind 的策略生产者名称 |
| `worker_fingerprint` | 该受信 C04 worker 的 64 位十六进制指纹 |
| `intelligence` | `sca` 使用 `vulnerability` 与 `malicious_package` 两项映射，每项含 `digest`、`updated`、`expires`。其余种类使用空对象 |

真实结果须为 `succeeded`、`confirmed`、`complete`、`pass`、无发现，且 C04 原报告满足其原有验证。SCA 必须由 D 的受信输入验证将实际快照绑定到相同输入摘要，快照摘要与 C08 策略匹配，更新时间匹配 C04 报告。当前 C04 通用发现缺少种类、阻断和确认字段，待 D/C 提供可信类型映射后再接真实误报审批。已有的 partial/unknown 或无 assignment 报告照常保留为观测。

## 平台写入与合并记录

同库固定候选的受控唯一写入和最终许可消费属于 C08 本轮联调。现有 B08 配置关闭了原生合并，尚未提供可采用的最终写入接口。在许可消费时同时锁住 head 与目标分支，校验目标旧值、候选树和父关系、提交签名、当前策略与证据、审批、时效和一次性许可。当前 C08 本地组件要求 head 已包含最新 base，执行器只在本地组件模式可用。本轮已按 [入口与失败清单](../acceptance/evidence/T-C08/platform-control-plan.md) 实测 staging 的每类相关入口、管理员、回退与恢复路径；[当前原始证据与摘要](../acceptance/evidence/T-C08/platform-control-index.json) 绑定精确源码、镜像和候选。

Gitea v28.3.0 的官方 `manually-merged` API 可为已存在于目标分支的提交写 PR 记录。临时 Gitea 的 C08 组件适配器在持有引用锁时复核 Gitea 仓库只读挂载，执行签名提交的引用事务，使用专用凭据记录合并，再回读 `closed`、`merged`、`merge_commit_sha` 和目标 SHA。C08 仅在回读成功后把请求标为 `merged`。Git 更新后无法确认 Gitea 记录时，请求为 `unknown`，已烧毁的许可不能再次使用。staging 已验证普通入口统一拒绝写入及标记，即使持管理员或标记身份凭据也没有例外。后端无发布端口，受信控制面才可经容器 loopback 写精确合并记录。[Gitea 路由源码](https://github.com/go-gitea/gitea/blob/v28.3.0/routers/api/v1/repo/pull.go) · [Gitea 记录逻辑](https://github.com/go-gitea/gitea/blob/v28.3.0/services/pull/merge.go)

`GET /merge-requests/<id>` 保留仓库访问检查。仅已通过 Gitea 合并记录回读的请求返回 `platform_merged: true`，并通过 `scope` 保留临时实例的验证范围。结果待确认或仅本地 Git 写入的请求继续返回 `platform_merged: false`。

| 联调依赖 | 文件与所需能力 |
| --- | --- |
| B08/B05 平台与 CI | `infra/platform/b08_hook.sh`、`b08_hooks.py`、`b08_sentinel.sh`、`b08.Caddyfile`、`receive-protection.md`。确立唯一 Git 写者与专用 Gitea 记录身份，证明许可、隔离、轮换、恢复和各普通入口的拒绝。B05 将受审固定 workflow 的实际输入、作业与清理关联到 assignment。 |
| C08/C04 任务与结果 | `services/integration/c08/c08/native.py` 的私有派发与 `services/integration/c04/c04/ledger.py` 的领取扩展已接通。一次性真实同候选已通过 Git 写入和 Gitea 读回；结果未知路径仍保留拒绝与已烧毁许可。现役部署需单独验证。 |
| D04/D05/D08 扫描与清理 | D05 的 `supply/input.py`、`supply/c04.py`，D08 的 `infra/scanner/prepare.py` 和 `controller.py`，以及 D04 清理证据。四类报告逐项关联同一候选。D08 覆盖候选、head 和 base 可达历史，D05 验证真实规则、工具、输入和双情报，D04 提供 daemon 清理证据。 |

联调交付应包含同一候选编号、四份原始报告的摘要和来源、许可持久记录、最终目标提交和 Gitea PR 读回结果。一次性 staging 已提供四类实际流水线、305 项写入/异常/恢复检查和最终合并证据，当前标志只代表 staging 验证。本轮结项审查见 `final/review.md`；现役生产部署及相应验收另行实施，不能由该标志开启。
