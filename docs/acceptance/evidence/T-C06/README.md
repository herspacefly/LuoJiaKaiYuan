# T-C06 当前交付与证据

**2026-11-20，C06 本轮单服务器固定受审演示完成。** 已在[原 PR #38](https://github.com/herspacefly/LuoJiaKaiYuan/pull/38)进行源码审查、修复和真实回归；受测源码 `06d9a32031ba810ba006d7a90598f56019731481`，基线 `aaa99622d97f1ca233e2ec068f9939653983cc32`。负责人本次明确授权 AI 自行审查、合并及清理；未冒签人类批准，未部署现役生产。

| 当前层次 | 结果 | 证据 |
| --- | --- | --- |
| 源码审查与修复 | 实际 NUL、网页表单旁路、超长数字、证据缺项和严格导出权限问题已处理 | [评审](review/review.md)、[原代码反例失败](review/red.txt.gz) |
| 本地回归 | C06 51、客户端44、C03 44、C04 75、C08 71、C09 49，共334项通过 | [C06](review/unit.txt)、各模块 review/*.txt |
| 原生 Gitea API | baseline11、同一专用 Token 真实撤销、分页/scope/私库和6类明确受控 HTTPS 故障代理通过 | [API](review/api-native.json) |
| OAuth/HTTPS/PG | 登录、迁移、任务、mTLS、审批与撤权93项通过 | [身份组合](review/auth-native.json) |
| 举报/分发/恢复 | 原有流程及输入/网页表单/真实 PG 正控共160项通过 | [原件](review/abuse-native.json) |
| 环境与清理 | 原三服务保持健康及原容器，临时测试栈清理，专用作业0 | [后查](review/postflight.json)、[串行命令与退出码](review/execution.json)、[服务器临时文件清理](review/server-cleanup.json)、[合并及最终清理](review/finalization.json) |
| 当前源码与历史证据 | 完整新源码清单；五项 C06 运行变更及两项 A07 基线变更分别绑定，不改旧摘要 | [结项](review/closeout.json)、[版本接续](runtime-transition.json) |

本地命令见[运行说明](../../../../services/integration/c06/README.md)及[执行记录](review/local-execution.json)。真实命令为 `.venv/bin/python services/integration/c06/verify_real.py --mode api|auth|abuse --allow-disposable-write --report <本次私有报告>`，在独立 root 私有 `/tmp/luojia-c06-*` 导出中按 api→auth→abuse 串行执行。依赖使用既有哈希锁，没有新运行库；服务器执行入口与完整命令见[运行脚本](review/server-runner.py)。

## 覆盖及使用边界

AC-API/PLATFORM/AUTH/GATE/ABUSE：错误/分页/scope/Token撤销、实时对象ACL、旧身份、CSRF、HTML转义、SQL/shell/路径作为数据、SSRF/分页地址、签名及结果重放、环境/容器绑定、清理失败、资源上限和依赖故障均有对应回归。C09 原举报者失去仓库权限后，仅可查本人最小受理状态；完整报告、任务、候选和身份撤销仍实时拒绝。

真实 Gitea/OAuth/TLS/PG 和受控 HTTPS 故障代理分开记录；固定协议报告不是实际 CI/扫描。没有调用商业模型或执行用户代码，没有把旧 C08/A07 完整流水线算作最终新源码的重跑。该部分历史结论仍属于原源码；本次只接收明确审查的解析/表单改动，不能签发平台许可。

## 保留的历史原件

根目录 `*-native.json`、原回归日志、作者自查及两次启动失败仍属于原作者源码 `a3c55c2` 等各自版本，供追溯，不作当前验收结果。原 C08 字节拒绝见[历史拒绝](historical-byte-refusal.txt)；旧摘要保持原值。新增[严格权限启动失败](review/history/eb4e2860/api-native.json)已确认初始化脚本0700/UID1000的读取问题；[此前通过版本](review/history/dacdea8f/execution.json)和最终版本各自保留真实源码及原始报告，没有改失败结果。

D09/D07 接续时使用合并后的默认分支和[新交接](../../../planning/ai-handoffs/T-C06/handoff.json)，不沿用旧运行摘要。当前任务无待补代码、迁移、接口配置或人工服务器操作。
