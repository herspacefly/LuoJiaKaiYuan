# C08 与 B/D 的具体文件方案

本文件是供维护者/非作者审查的方案，**不是 B/D 已批准或已实施的授权记录**。本任务只改 C 的服务、契约、交接和证据。现役 B08 的原生 merge 继续关闭；不用临时 permit OID 白名单代替安全证明。

| 文件/接口 | 维护者 | 具体需求与边界 | C08 已有对接/待确认 |
| --- | --- | --- | --- |
| `infra/platform/b08_hook.sh`、`b08_hooks.py`、`b08_sentinel.sh` | B | 若采用唯一写者方案，所有普通 receive/Web/REST/SSH 对保护 ref 必须先拒绝；安装/首写/重同步/恢复和摘要哨兵成组更新。不能允许管理员通过其它直接 ref API 绕过。 | 本地原生 Git 事务已验证；对这些文件尚无修改，需 B/D 评审安装及全入口反例 |
| `infra/platform/b08.Caddyfile`、`receive-protection.md` | B | 精确管理/用户网络分隔，原生 PR merge/branch/tag/导入/fork/模板等旁路保持关闭；关闭不能冒充已验许可消费。 | C08 无公开执行/许可接口；当前没有提出开放原生 merge |
| C08 受控唯一写者及 Gitea 官方 PR 状态衔接 | C，B 审平台 | 覆盖全部写者后，使用成熟 Git 多 ref prepared 事务 + 可信签名；在锁中核验 head/base/候选树/父关系/策略/时效/nonce。需另验证 Gitea 原生 PR 元数据一致性，不能直接写其表。 | 当前只有明确本地组件，默认生产不可激活；需要正式选择/评审与真实 Gitea 拒绝/正控 |
| `services/scanner/luojia_scanner/supply/input.py`、`supply/c04.py`、`demo/prepare.py` | D | 保留正式 D05 校验；为受审固定 C08 候选增加由控制器持有的 assignment，绑定实际 base/head/candidate 与 generation/策略、profile/双情报 pin；不能只换 packet 的 SHA 字段。 | 已读 PR #30 实现，现有固定输入/报告可观测但不覆盖整个 C08 许可；未改 D 文件 |
| `infra/scanner/prepare.py`、`controller.py`、D08 固定 manifest | D，B 审隔离 | 新固定样例须覆盖候选、head、base 的全部可达历史和精确 OID 集，保留原生结果/来源/清理拒绝；不得把现有任一 clean case 当任意新候选扫描完成。 | C08 从真实 C04 RuntimeProof/Report 原样收集不可放行观测；不重写 native binding |
| `infra/runner/actions_policy.py`、`actions_samples.py` 与 D04 回归 | B/D | 精确 job、工作流、镜像、输入、lease/fence 与 C08 assignment；隔离/销毁需受信 daemon 检查；不得用用户 workflow 成功或 ACK 代替。 | C08 可观测现有真实回执与拒绝未确认清理；完整同一候选流水线仍需实际验证 |

实现接口在 `c08-gate-v1.md`；独立库新增 `c08_*` 表，不改 Gitea 表、不把 Docker socket 或平台管理/签名钥匙交给应用/worker。后续获准的联动由对应 AI 做实现、测试和回归，成员不用手写代码。没有许可消费正控、竞态、重放、管理员/多入口拒绝及真实必需报告前，C08 readiness.integration_ready/acceptance_ready 保持 false。
