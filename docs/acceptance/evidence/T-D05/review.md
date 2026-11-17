# PR #30 代码审查、修复与范围

2026-11-17，负责人要求对 D05 做源码审阅、直接在原 PR 修复，明确授权合并与本任务无用分支/文件清理；PR 的[负责人原话](https://github.com/herspacefly/LuoJiaKaiYuan/pull/30#pullrequestreview-5930180496)还明确原创规则采用 MIT、缺失材料由 AI 补齐。本会话授权进一步包含合并和清理，不沿用旧记录中的“尚未授权自合”。不修改仓库保护、成员权限或生产策略，不冒签 B/C 人类评审。

审查对象为原 head `8e5a234669e461f08bec7fb8a1698580c1e49b2f`，另发现服务器尚未推送的同任务后续提交 `46b9121`、`b162bc8`，检查 diff 后通过 Git bundle 快进恢复。当前受验代码为 `f4ea0921a3b23bee82ef4378e9dff4ea37e2bc4d`；后续交付提交只更新文档、证据与索引。

## 发现与处理

| 级别 | 代码路径与问题 | 处理与验证 |
| --- | --- | --- |
| P1 | 原 `demo/controller.py`、`supply/report.py` 在平台控制器内重算扫描，因而重新解析扫描输入 | 收入已恢复的 46b9121 修复：源码/锁文件解析只在受限容器；真实接收用固定元数据与作业外 daemon/销毁证明。回归显式禁止控制器调用 parser/scanner；真实 C04 通路另验 |
| P1 | `supply/service.py` 把 base/head/candidate 解析放一个 try 中；旧版本不支持会连带跳过候选恶意包检查 | 分树解析，独立检查候选版本；保留 block 发现与比较覆盖缺口，不能转成 pass。新增回归在修复前失败、修复后通过 |
| P1 | `supply/sast.py` 先遇到不支持语言就中止全部源码扫描，已支持文件的危险模式也被隐藏 | 支持文件继续扫描，不支持路径只记摘要；保留已发现风险并报告 unsupported。新增混合语言回归先红后绿 |
| P2 | `supply/collector.py` 未采用 OSV 的包级 severity、原评分来源，多 limit 事件还被当作重复闭区间 | 支持包级评分及来源；全局/包级评分同时出现时按规范拒绝歧义。limit 按独立上界并集处理；未知语义仍拒绝。回归复现旧缺陷并验证边界 |
| P2 | 原情报采集仅有可注入 transport 的逻辑；缺官方完整性/当前性实证 | 补独立操作员更新命令，OSV 完整分页、OpenSSF 固定提交精确包目录与 blob 哈希；四个公开坐标取得真实双源数据并精确匹配，保留回执及逐源许可。绝不下载包载荷 |
| P2 | 原创规则许可 pending；交接写尚未建 PR、联调 NOT_RUN，与已有成果不一致 | 负责人明确选择 MIT 后补通知、范围和摘要；更新三份交接和统一入口，保留失败/旧证据，不填他人签名 |

审查沿输入树完整性、来源/版本/依赖边、七规则实际含义、工具进程参数、情报版本范围/评分/撤回/时效、候选风险保留、报告身份/绑定/ACL、B04 生命周期逐段追踪。七规则只覆盖声明的语法模式，不是通用跨文件污点分析。npm optional/peer 缺边等不支持情况保守拒绝；PyPI 完整性依赖受信控制面声明，不把直接依赖清单当作完整依赖图。

## 验证与实际限制

以[当前证据索引](README.md)和原始 JSON/测试日志为准。测试包括可信合成输入/明确替身、真实 B04 Semgrep 容器、一次性 Gitea/PostgreSQL/OAuth/TLS/mTLS 的 C04 通路、独立官方元数据更新/匹配，四层证据分别标识。D03 案例里漏洞/恶意包仍为合成情报；官方情报测试没有执行仓库 parser 或安装包，不能互相冒充。

本次增加候选风险保留后，在完整固定案例协议回归中发现五个错误案例的 base-only 库存不兼容真实接收器。已修正：候选解析失败时保留有界失败报告，不能把旧版本库存当作候选覆盖；28 个固定案例逐项进行协议校验，再运行真实容器复验。

本轮仅固定受审无害单服务器演示。`state=FIXED_DEMO_NO_GATE_PERMIT`；负例可证明未命中声明的规则，不能产生完整安全通过或合并许可。C04 报告仍 `gate_eligible=false`，D08 历史密钥结果独立必需。C08 正式合并接线、任意上传安全、生产、全语言/全生态、商业模型以及人类 B/C 签署没有在此冒称完成。

## 官方数据来源与分类

- [OSV schema](https://ossf.github.io/osv-schema/#affectedseverity-field)：包级评分、版本范围及 limit 的正式语义。
- [OSV 查询分页](https://google.github.io/osv.dev/post-v1-query/)；[数据来源与许可](https://google.github.io/osv.dev/data/)：GHSA/PYSEC 为 CC-BY-4.0，OpenSSF 为 Apache-2.0，不混作同一许可。
- [GitHub Contents 限制](https://docs.github.com/en/rest/repos/contents#get-repository-content)：单目录上限1000；本次实测生态树超过100000而截断，因此更新器对精确包目录查询，在上限处拒绝，不从截断总树推导清洁。
- [MAL-2025-20690 原记录](https://github.com/ossf/malicious-packages/blob/787bf756ec6e6257d3849ca9e5dfd1b2509163e0/osv/malicious/npm/flatmap-stream/MAL-2025-20690.json)：明确记载 flatmap-stream 含恶意代码。本次只将该固定 ID 分类为 malicious；其余未分类报告保持 review。

CC-BY-4.0 数据的原字段、来源/署名保存在 `official/provenance.json`，原始记录归 GitHub Advisory Database/PyPA Advisory Database 及其作者；项目的精确版本投影与归一化属于转换。许可链接为 [CC-BY-4.0](https://creativecommons.org/licenses/by/4.0/)。OpenSSF 报告归该项目贡献者，见 [Apache-2.0 通知](https://github.com/ossf/malicious-packages/blob/787bf756ec6e6257d3849ca9e5dfd1b2509163e0/LICENSE)。这些数据许可不改变工具与原创规则的许可。
