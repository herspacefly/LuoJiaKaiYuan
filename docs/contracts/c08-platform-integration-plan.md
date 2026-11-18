# C08 与 B、C、D 的接续说明

C08 已实现候选审批台账、私有 C04 报告入口、本地签名 Git 事务和 Gitea 记录回读。C04 现行解析器只有固定分支模式，真实 B05、D05、D08 运行还没有产出同一 C08 候选的完整四类结果。B08 继续关闭 Gitea 最终合并，直到受保护分支的所有写入都受同一控制路径约束。

## C04 派发与报告契约

C08 私有控制器和 C04 可共用 integration 数据库。浏览器和 worker 看不到注册、派发绑定、报告采集、许可签发和消费入口。

1. C agent 从 Gitea 读取普通同库 PR，确定作者和 head/base。平台生成受审签名候选与完整输入清单。调用 `Service.register(binding)` 取得含代次的候选编号。
2. C04 私有解析器生成 `Task.binding`，其中 instance/repo/PR/head/base/tree 必须与 C08 一致，C04 的 `policy_digest` 继续使用当前私有 profile 集合的摘要。C04 私有 profile 保留 `input_digest` 和四项工具控制摘要，并加入下表字段。供各控制器使用的输入字节由各自 profile 的 `input_digest` 固定。
3. 同一个数据库事务内调用 `Ledger.enqueue(...)` flush 新任务后，调用 `c08.native.assign(service, candidate_id, task_id)` 一次性提交两者。worker 在提交前无法领取任务，失败时一起回滚。同一任务重试登记幂等。替换任务必须有更晚的创建秒，且会清除当前有效结果、使旧许可失效。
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

先由 B/C 实现并验证同库固定候选的受控唯一写入，再接入 C08 许可消费。在许可消费时同时锁住 head 与目标分支，校验目标旧值、候选树和父关系、提交签名、当前策略与证据、审批、时效和一次性许可。当前 C08 本地组件要求 head 已包含最新 base，执行器只在本地组件模式可用。B/C 需单独验证 Gitea 暴露的每条写入口，包含管理员、回退与恢复路径。

Gitea v28.3.0 的官方 `manually-merged` API 可为已存在于目标分支的提交写 PR 记录。C08 的 `gitea_observer.verify_open` 和 `verify_merged` 已在本地临时 Gitea 实例验证。仅在已持久确认精确 Git 写入后，使用专用身份记录这次合并，并回读 `closed`、`merged`、`merge_commit_sha` 和目标 SHA。操作结果未知时记录待对账，旧许可仍已消费。Gitea 标记接口只更新该 PR 的合并记录，受控 Git 写入仍需 B/C 确立。B 确认普通用户及管理员日常入口无法调用受控写入或标记路径。[Gitea 路由源码](https://github.com/go-gitea/gitea/blob/v28.3.0/routers/api/v1/repo/pull.go) · [Gitea 记录逻辑](https://github.com/go-gitea/gitea/blob/v28.3.0/services/pull/merge.go)

| 接手 agent | 文件与交付 |
| --- | --- |
| B | `infra/platform/b08_hook.sh`、`b08_hooks.py`、`b08_sentinel.sh`、`b08.Caddyfile`、`receive-protection.md`。确立唯一 Git 写者与专用 Gitea 记录身份，证明许可、隔离、轮换、恢复和各普通入口的拒绝。B05 将受审固定 workflow 的实际输入、作业与清理关联到 assignment。 |
| C | `services/integration/c04/c04/ledger.py` 的授权 PR 解析和派发入口，及 C08 控制器。接通私有 assignment 并协调实测 Git 事务、Gitea 读回和未知结果对账。继续验证 SC-18–27 的实际受控合并场景。 |
| D | D05 的 `supply/input.py`、`supply/c04.py`，D08 的 `infra/scanner/prepare.py` 和 `controller.py`，以及 D04 清理证据。四类报告逐项关联同一候选。D08 覆盖候选、head 和 base 可达历史，D05 验证真实规则、工具、输入和双情报，D04 提供 daemon 清理证据。 |

联调交付应包含同一候选编号、四份原始报告的摘要和来源、许可持久记录、最终目标提交和 Gitea PR 读回结果。现有记录只证明对应组件行为，实际四类流水线和受平台控制的最终合并保持 `NOT_RUN`。
