# T-D01 共享章节评审稿

2026-11-07，`d01-review-v0.1-draft`。用户已确认本设计的 W1 评审无问题并要求 Done，见[user-confirmation.md](user-confirmation.md)。以下仍为**供维护者收敛的建议文本/待冻结接口**，未修改共同文件、未冻结契约、未签核心选型。维护者由其 AI 在获得同意后应用并回归；执行 AI 不冒签 A/B/C。

| 待维护文件/章节 | 维护者/评审 | 建议与理由 |
| --- | --- | --- |
| `docs/decisions/0001-platform-baseline.md` 静态扫描行与成本 | A；B/C/D | 保留架构提议；候选固定为 Gitleaks v8.30.1 / Semgrep CE v1.184.0 / OSV-Scanner v2.7.0；源码SHA与许可见sources.json，二进制摘要待验；Semgrep原创规则优先，公共规则许可另审。A03确认后才能成为采用记录 |
| `docs/security/code-security-plan.md` Push后扫描、策略预算 | A协调、D维护规则；B审资源/接收、C审门禁 | 用下方“支持和新鲜度”替换泛化的首批语言/生态承诺，不新增P0豁免。资源依旧假设，B04/B08/D05/D08实测后冻结 |
| `docs/contracts/integration-boundaries.md` 数据对象、worker、模型范围 | C；B/D | 合并下方字段草案进C01唯一契约，保持公开kind=secret/sast/sca，恶意包为sca结果内独立数据类型，不额外创造公开任务kind或第二套API |
| `docs/acceptance/criteria.md` AC-SCAN/SUPPLY/AI 与 `docs/acceptance/security-cases.md` SC-04/10–16/26/38–39 | D维护证据；A签结论，B/C交叉评审 | 按cases.json细化现有ID的输入/预期，保留原编号和全部原判据；文档静态检查与真实正反例分层，补上供应商地区/费用/撤权外发反例 |
| `docs/research/security-sources.md` S17–S20 版本限制 | A；D领域 | 引用本任务固定工具/源码/许可快照与Semgrep规则许可边界，保留既有S编号；滚动文档不当生产规则或数据镜像 |

## 建议文本：支持和新鲜度

首批受控SAST范围为Python和JS/TS的项目原创规则，7组规则对照逐项验收；CE引擎LGPL许可不替代公共规则许可。SCA只支持npm package-lock v2/v3完整依赖、具有来源/目标环境/传递完整性声明的扁平PyPI精确版本清单；range/URL/include、未知来源/锁版本/解析失败为coverage_gap。secret、SAST、SCA分别验收；SCA漏洞和已知恶意包情报分别冻结来源/快照/类型/匹配版本。上游源码SHA和数据仓库元信息不等于生产镜像完整性证明。

每24h同步，48h到点失效；报告24h到点失效，候选/工具/规则/策略/情报变化立即失效。不可通过重新下载旧数据重置有效期；保存可信上游检查、源数据时间、获取时间与完整性清单。刷新失败只允许使用完整可信且未过期缓存。缺来源、未来时间、未知时钟、损坏、缺覆盖、失败或过期均不放行。

SCA保存原始CVSS版本/向量和受审计算结果，High≥7.0、Critical≥9.0；缺失/冲突不自动降级。已知恶意包独立分类，精确匹配阻断，边界研究记录review且不签安全通过。SAST依批准rule ID映射，不能直接把Semgrep ERROR当CVSS。例外继续遵守T-A10的精确、短期、一次性约束，不豁免真实秘密/已知恶意包或确定性前提。

## C01 worker 评审字段（不是正式API Schema）

沿用当前v0.2草案；唯一正式v1由C维护，本任务`design.schema.json`只约束W1设计资料。

| 对象 | 建议字段/语义 | 验证与失败 |
| --- | --- | --- |
| 任务分配 | task_id/attempt/lease_nonce、worker_id、instance/repo/PR、head/base/candidate_tree、policy_digest、profile_digest、input_manifest_digest、expected tool/rule/intelligence digests、deadline | worker只能接收已派任务，重验租约和输入摘要；禁止浏览器直接提交结果、任意repo URL/shell/镜像/宿主路径 |
| 单能力结果 | kind=secret/sast/sca，execution状态、coverage=complete/partial/unsupported、verdict=pass/block/review/unknown、清单/实际扫描路径/跳过原因、tool/rule/input/output digests、开始结束UTC、redacted findings | 退出码是字段之一，不可推出pass；partial/unsupported/未知/解析错误不能满足必需检查 |
| 情报 | sca内 vulnerability 和 malicious 独立snapshot对象；origin/type/ecosystems、source_checked_at/source_modified_at/fetched_at/expires_at、digest、fresh/stale/unavailable | 任一路缺失/过期/损坏则sca不能pass；源时间与抓取时间不能混用。unknown不同于fresh |
| 结果验真 | 固定worker身份认证、任务nonce/lease/候选绑定、输出摘要和版本；服务端验真结论另存 | JSON里自称trusted/signature_verified不作为证明；重放/跨库/旧策略拒绝，不让同名status签许可 |
| 发现 | advisory/rule、规范化registry/ecosystem/name/version、原始severity和映射、path/line、脱敏fingerprint | 真secret不入消息/原始日志；HTML作为数据；未批准字段/超长消息拒绝 |
| AI请求/结果 | 授权diff清单与摘要、模型profile/条款版本、授权有效期、候选、预算预留/attempt/usage、AI标记 | 授权/候选/ACL变化终止；unknown账单保守占用，不通过返回200掩盖上游失败；不保存完整私有提示词 |

建议错误分类：C维持现有HTTP契约，新增内部原因 `COVERAGE_GAP` / `INTELLIGENCE_STALE` / `TOOL_FAILED` / `REPORT_BINDING_MISMATCH` / `BUDGET_EXCEEDED` / `OUTBOUND_NOT_APPROVED`，均待C命名确认。对外无权对象仍404、策略输入422、任务执行失败查终态，不把发现风险等同工具异常。

不提供合并许可签发实现；最终expected_old_oid、candidate父关系、60s一次性nonce及可信生产者依C07/C08实验证明后冻结。报告fresh/complete/pass也不能单独完成审批/事项/最终ref门禁。

AI内容保留候选沿用T-A10：仅脱敏结果/报告30天、用途审计180天；本地原始私有提示词/源码不持久化，临时候选作业后清理、异常不超过24h；到期删除/撤权后查询由C/B实现并实测。供应商保留按已接受的API合同另计，本地删除不能推导供应商已删除。A/D确认用途、B核容量/备份残留、C核生命周期后再冻结。

## B 资源与 A 采用决定

B核对每作业2vCPU/2GiB/4GiB/120s/并发1与B01执行区8vCPU/16GiB的配额、峰值和其他任务竞争；接收10s/512MiB/50000对象/并发2为既有起始预算。要求最大合法、超量、冷热启动、超时/崩溃/清理与升级复验，不承诺当前吞吐。扫描前B04隔离必须真实通过。

A在A03决定候选/分发许可、P0支持范围与资源；在A07后决定是否进入AI（$0.05/任务、$1/日、$10/月均未获批准）。A/D确认模型实际地区/账号、合同/训练/保留和具体外发范围，B确认出口及注入；OpenAI/Anthropic地区未覆盖中国大陆不能用代理规避。DeepSeek只列补充调查，不默认满足API数据条款。

D01没有开发/联调任务前置；本任务W1评审通过已由用户确认。未来B04/C07/模型配置只阻后续相应运行，不把这些未来条件写成D01必须实扫才可文档结项。原PR #7已合入，W1记Done；各领域具体采用签核未提供，继续pending，不冒签姓名或扩大为正式采用。
