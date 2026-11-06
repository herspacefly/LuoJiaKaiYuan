# T-B01 协调评审稿（b01-design-v0.1）

日期：2026-11-06，Asia/Shanghai。作者：B 角色 AI。负责人已接受 T-B01 的 W1 文档交付并授权复核后合并，见[确认记录](user-confirmation.md)；核心采用决定与 C/D 领域意见仍 pending。本稿交 A 协调，不直接改写共享 ADR-0001/0002 或安全策略，也不把候选冻结为已采用。完整目标仍是全面复刻 GitHub；本稿仅覆盖 W1 平台基础和接收安全的设计输入。

## 交 A03 的具体提议

建议在 ADR-0001 的“建议组合/核验/确认”原章节合并以下内容，而非追加已部署结论：Gitea 28.3.0 rootless + PostgreSQL 17.11 + Caddy 2.11.9 + Linux Engine 29.9.3 / Compose 5.7.0；Runner 5.0.0 仅作后续独立执行区实验候选。版本日期、官方来源、资源/存储和未定摘要见 [system](../../../architecture/system.md) 与 [候选示例](deployment-plan.example.json)。所有运行、兼容、恢复和隔离状态为 NOT_RUN。部署日重新审公告并锁定平台/架构 manifest 摘要，才能形成部署锁。

理由：复用既有 Git/身份，PG 17 保留较长支持期，Caddy 减少 TLS 维护配置；Compose 满足单平台节点初期规模。Nginx 可替代 Caddy，但本轮未完成等深度版本验证；不把“资料多”当已通过。GitLab 保留 ADR 中备选；Kubernetes 和额外消息中间件暂不引入。若 Gitea 全局策略/最终 ref 正式扩展无法满足要求，由 A 协调新 ADR 比较成熟平台，不由 B 暗改上游核心。

旧文档统一以 1.25 调研；当前官方已是 28 系列，旧结论只作待复验清单。28.0 的出口 strict 迁移、28.3 的 scope/账号关联/工件修复及 Runner 5.0 的 Git/变量/runs-on 变化均纳入 [实验 E01/E09/E13/E15](experiments.json)。Runner 新文档存在 job daemon 暴露路径，必须显式禁止并测拒绝；新 token 权限文档不使旧 ACT-04 自动变为已支持。

## 交安全协调的配置映射与未决项

保持 ADR-0002 与既有安全阈值：100 MiB 普通 blob、10s/512 MiB/50,000 对象/账号并发 2；24h 报告、48h 情报、60s 一次性合并许可。B 不修改或放宽规则。本稿建议的 pack 128 MiB、quarantine 2 GiB、全局接收并发 4、每库 10 GiB、20s 接收进程墙钟限制是待压测的资源护栏，不是 Gitea 原生键名或已生效策略；最迟 B08 开放前由 A/B/C/D 冻结。压缩 pack 限额独立于解压对象预算；不能通过拆包逃过整库额度或新可达历史扫描。

需要 C01 明确：稳定 instance/repo/user ID、完整 refs 批次摘要、head/base/tree/父关系、policy/tool/rule/intelligence、可信结果生产身份、一次性 nonce 消费、时钟和最终 CAS 失败语义。当前 [契约](../../../contracts/integration-boundaries.md) 是现有设计，B 不新增平行 API；新值是 C 待评审输入。Webhook 签名只能认证事件，不能代替合并授权。C 应确认故障时拒收/拒合并的协议映射及维护模式下停止所有写生产者的方法。

需要 D01 明确：接收 secret 引擎/规则摘要、无害阳性与阴性、支持生态、情报来源和扫描峰值；当前先按 1 个同步 secret 槽 + 1 个异步扫描槽 + 1 个 CI 槽预算，隔离和队列故障均不得自动放行。隔离后仍需 D04/D08 复核，不以镜像标签或容器同网当隔离证明。

A 确认拟定日备份 RPO ≤24h / RTO ≤2h、平台/执行区/独立备份预算及评审容量；恢复时必须恢复全局策略、ACL/签名信任并废弃旧许可，不能只校验 Git 对象。30 天排期是否容纳能力返工由 A05 确认，不能以到期为由免实验。

## 评审动作及当前状态

| 评审者 | 需决定/检查 | 状态 |
| --- | --- | --- |
| A 张宇翔 / herspacefly | 核心候选、资源/RPO/RTO与排期；协调 ADR/安全配置稿 | pending |
| C 林钰桐 / PYbCu | URL/身份/所有写入口与最终 ref 契约、备份停写与恢复幂等 | pending |
| D 汪梦琪 / JJLR7 | 隔离/secret 资源、实验反例、许可及镜像供应链证据 | pending |

以上领域决定留待后续协调，未伪造 C/D 意见；负责人本次明确无需以独立 review 阻塞 B01 文档结项。进入部署仍需 A03/A05，实际联调需 B02/B04 和相应契约/样例；用户批准文档完成不代表这些运行门禁通过。
