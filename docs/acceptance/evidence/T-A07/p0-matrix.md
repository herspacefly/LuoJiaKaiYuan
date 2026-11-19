# 本轮 P0 与安全信号对照

本表保持原 [AC 标准](../../criteria.md)和 [SC 用例](../../security-cases.md)；只是固定受审无害单服务器的证据映射，不删除更广的产品要求。最终是否通过以本任务退出决定和独立审查为准，未完成的本轮实测不能用本表文字代替。

| P0 / SC | 本轮必须保留的行为 | 实际证据入口 | 解释与边界 |
| --- | --- | --- | --- |
| AC-PUSH / SC-01–02 | 身份/ACL、对象/ref 不合法时 refs 不变 | [当前复验索引](README.md)、[B08 原全入口证据](../T-B08/README.md) | HTTP/SSH 固定测试身份；解析对象，不执行仓库代码 |
| AC-PUSH / SC-03–05 | 100 MiB、跨历史/tag/ref 密钥、仓库 ignore 不降级 | [当前复验索引](README.md)、[D08 原样例范围](../T-D08/README.md) | 密钥为合成文本；大小和其他资源门禁独立，无跳过扫描放行 |
| AC-PUSH/GATE / SC-06–09 | 保护 ref、入口关闭、工具/预算/超时整组拒绝、重同步/恢复前关闭写入 | [staging 正向](baseline/confirmed.json)、[未知结果](baseline/unknown.json)、[当前接收复验](README.md) | 未覆盖入口关闭；恢复在一次性实例操作，不重建现役平台；跨版本路线不属于本轮 |
| AC-SCAN/SUPPLY / SC-10–11 | 完整依赖解析，漏洞与已知恶意包各自匹配，不能相互代替 | [官方四坐标](intelligence.json)、[来源/许可](intelligence-provenance.json)、[当前容器复验](README.md) | 只查询预定公开坐标的 JSON；固定 D03 扫描作业的情报是明确替身，不能称全量官方覆盖 |
| AC-SCAN / SC-12–13 | 历史/增量/规则重扫；固定 Python/JS 正反例；不支持显示缺口 | [密钥与 SAST 复验](README.md)、[可信服务内回归](scanner.txt) | 首批语言和生态的固定 profile；不宣称全语言或任意载荷安全 |
| AC-SUPPLY / SC-14–16 | 高危新增/既有恶意包保持阻断；情报/摘要漂移、缺失/过期、路径与安装 hook 不放行 | [扫描回归](scanner.txt)、[正式 C08 四原生报告](baseline/confirmed.json)、[本轮容器复验](README.md) | 静态解析数据，无依赖安装/仓库脚本执行；发现分支在本地规则和真实扫描样例验证，原生 C08 非 clean 仍拒绝 |
| AC-GATE/CI / SC-18–20 | 缺失/失败/skip/删 workflow/同名假状态/别库旧 SHA 不出许可 | [正向 152 项](baseline/confirmed.json)、[未知 153 项](baseline/unknown.json)、[C08 71 项协议/状态机](gate.txt) | 显示 context 不是可信来源；四类实际任务、报告、候选与清理分别核验 |
| AC-GATE / SC-21–24 | head/base/策略变化、并发/重放、旧审批/自批/未解决事项/管理员旁路均拒绝 | [正式语义汇总](baseline/semantic-validation.json)、[原始两组检查](baseline/confirmed.json)、[事项与审批回归](gate.txt) | 实际 staging 写入口/管理面均关闭或严格控制；审查主体不同与实时 ACL 独立检查 |
| AC-GATE/CORE / SC-25 | 可信签名、单父线性候选、精确 tree/parent/ref/PR 回读及删除拒绝 | [最终 merge/target SHA](baseline/confirmed.json)、[unknown/permit burned](baseline/unknown.json) | 只在实际 Gitea PR 元数据与目标引用精确吻合后认定 merged；原生结果未知不退款重放 |
| AC-GATE / SC-26–27 | 工具/覆盖/过期/风险拒绝，精确例外不能豁免安全前提或真实密钥/恶意包 | [扫描回归](scanner.txt)、[C08 风险/例外协议](gate.txt)、[实际拒绝矩阵](baseline/confirmed.json) | 原生只接纳 clean 报告；例外正反例为协议层，不声称任意真实带发现流水线已上线 |
| AC-ISO / SC-28–30 | job 无 Token/socket/平台卷、网络实际拒绝、每作业销毁、限额/进程/标记/身份撤销 | [B04 基础](baseline/b04.json)、[D04 当前全矩阵](README.md) | 原生控制面 Token status/refs=201 的限制保留；不注入 job 的配置才是本轮有效边界，不称原生 Token 最小权限通过 |
| AC-CI/ISO / SC-31–33 | fork/高权触发器、缓存/工件、浮动 action/image/未知来源拒绝 | [D04 准入与原生矩阵](README.md)、[Runner 288 项](runner.txt)、[D04 117 项](isolation-fixed.txt) | 证明固定准入拒绝，未开放任意 action/工件，不执行外部 fork 或未知代码 |
| AC-JOB / 持久任务 | 精确私有派发、任务/租约/fence、可信 worker 与报告绑定，不把 HTTP200 当策略 PASS | [四实际作业/PG/mTLS](baseline/confirmed.json)、[C04 75 项协议替身](jobs.txt)、[原真实事件范围](../T-C04/README.md) | 现有全事件/恢复分项按原始 SHA 供证，本轮重跑真实候选报告派发和入账；不重做 C04 |
| 原 P0 / SC-34–37、40–43 | 平台自身授权/渲染/验签及举报处置不能删除 | [原标准](../../criteria.md)、[后续 C06/D09/D07 任务](../../../planning/backlog.md) | M4/最终发布继续按自身技术前置验收；本轮 C08 使用现有 C03/C04 边界，A07 不代签完整平台/处置/发布 |

SC-17/38/39 是未选择的 P1，不将未调用商业模型当 P0 阻塞。新的部署版本、恶意逃逸或破坏性压力实验不属于本轮待办。原规范更广的验收仍保留，单机演示通过不能自动扩大为完整安全基线或生产通过。
