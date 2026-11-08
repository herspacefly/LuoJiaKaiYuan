# T-C07 最小边界实验交付证据

2026-11-08，Asia/Shanghai。作者：C角色Codex；非作者B/D评审NOT_RUN。当前任务只交最小实验探针、固定输入/预算/故障协议和真实执行入口，不写生产控制器或修改平台hooks。

输入：默认分支 `bb40e0a3d0901c5b7aa46bf2a73186191a0a8b0b`，tree `d67c0eb9c0715a8c4fa0898479d91d6bc0cd1737`。复用同一远端SHA已逐blob校验的200文件导入树，独立C07-current工作树；不混入C02未合并PR #12代码/交接。原T-C07工作区的dependency-snapshot.json原样保留，不作为本次前置证据。Git origin fetch/push匹配指定仓库，HTTPS fetch退出128（无法读取认证用户名），不重复索取Token；连接器实时只读查询成功，实际远程发布另见交接进度。

A05 PR #11、C01 PR #6已Done，开发条件满足；在上述明确SHA读取B02/B04/D03 handoff均404，C07旧handoff也不存在，未预建空前置或伪造隔离。完整前置source信息见 [dependencies.json](dependencies.json)。

## 本次实际检查

| 命令/操作 | 实际结果 | 范围与证据 |
| --- | --- | --- |
| `PYTHONPATH=services/integration/c07 python3 -m unittest discover -s services/integration/c07/tests -v` | PASS，40测试，退出0 | tests.txt；协议替身/本机可信Git与自建空树commit；不是真实Gitea，不执行样例代码 |
| `PYTHONPATH=services/integration/c07 python3 -m boundary_probe coverage --report docs/acceptance/evidence/T-C07/coverage.json` | BLOCKED，退出2（预期） | 当前37个真实案例NOT_RUN、21入口NOT_PROVEN_KEEP_CLOSED、production_authorization=false；不是失败后放宽门禁 |
| 最早测试导入 | FAIL，退出1，SyntaxError | 新测试多行with缺括号，未执行用例；修正测试语法后33项通过，日志test-first-run.txt。后续新增边界反例后40项通过，未删/跳测试 |
| JSON Schema/例子、AST/TOML/JSON、任务/SC映射、格式/本任务链接、handoff完整Schema | 见 verification.json | 静态验证，不使用旧报告冒充本轮运行 |
| 真实首写/HTTP/SSH/Web/API/merge/导入等21入口 | NOT_RUN | 缺B02平台/B04隔离/D03固定样例及版本/身份/仪表；未在协作GitHub或平台主机做破坏性实验 |
| 真实hook重同步/升级、管理员旁路、最终ref锁内CAS/候选绑定/重放 | NOT_RUN | 仅实验设计和候选比较替身，不能据此宣称扩展点可用或不可用 |
| B/D非作者评审/核心采用 | NOT_RUN | 作者AI不冒签，不把A03/A05任务级豁免用于本任务 |

40项测试包括固定批次摘要/refs/OID、缺项/非法/重复JSON、候选每个字段错绑及精确到期/重放、首写空库、部分多ref更新绕过、同名状态不产生安全通过、版本/身份/仓库不符、缺隔离/评审/证据/前序SHA、一个PASS不能盖住另一个FAIL、配额/超时终止、干净对象复制不继承恶意来源配置、symlink/alternates拒绝、Token header/不回显错误体/重定向拒绝、所有案例即使自称real成功也不会授权开放入口。

源代码与协议分别见 [探针说明](../../../../services/integration/c07/README.md)、[机器协议与案例](../../../contracts/c07-experiment/README.md)、[B联动方案](../../../contracts/c07-experiment/platform-coordination.md)。运行和测试均为标准库，无新增安装依赖或依赖锁、服务/模型/扫描/CI启动。CLI的真实receive/status路径有实际实现；其余入口、生命周期和原子竞态需要目标配置后由C AI接续适配，现有采集器不能冒充这些验证已自动实现/运行。

## 分层结论与下一输入

implementation_ready=true（最小实验工具与协议可审），integration_ready=false，acceptance_ready=false。整个T-C07未完成，保留Draft；无任何入口被认定SUPPORTED或已关闭配置。本工具的KEEP_CLOSED是要求，未执行B平台变更。

B提供：真实B02 URL/API/HTTP/SSH/版本和临时c07库/普通身份、安全注入位置；B04基础真实隔离及D在明确SHA的复核、可信接收轨迹和锁/事务实验暂停点。D提供：D03无害样例固定OID、预期及可追溯清单。C AI负责适配/执行、收集实际ref/响应/身份、修复复验，不把补代码交给成员；缺目标配置前不猜管理命令/覆盖hook。若有真实绕过，按案例保留证据、保持未覆盖入口关闭/不可见，由A/B/C/D评审底座正式扩展点或成熟替代，不能拿事后扫描替代接收前控制。

本次测试临时bare库由上下文清理，子进程已等待/关闭；未改真实数据、远端权限、默认分支或运行真实推送/伪状态实验。源SHA/分支/PR以 [handoff](../../../planning/ai-handoffs/T-C07/handoff.json)及PROGRESS为准。
