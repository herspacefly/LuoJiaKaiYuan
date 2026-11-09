# T-C07 最小边界实验交付证据

2026-11-09，Asia/Shanghai。C角色Codex；B/D非作者评审NOT_RUN。只实现最小实验探针与协议，不实现生产控制器或修改B平台hooks。

## 当前结果

已merge核实的默认基线`610582fc3949e5a4057e86b550252185ee8ebbcb`，完整树`9eb9fb38f071e238256948051e7ccc7bcc599efa`。A05/C01/B02/D03已Done；B02仅受控本机范围，主实例仓库写入/SSH仍关闭。D03固定输入已适配；B04主线交接仍404，但新发现Draft PR #16（head `1b4a39a`）的本地实现；[原始交接快照](b04-handoff-snapshot-2026-11-09.json)表明真实独立节点验证和D复核仍NOT_RUN，不构成联调放行。当前前置证据见[新快照](dependencies-2026-11-09.json)，[原快照](dependencies.json)保留为11-08历史记录。

| 本次命令/操作 | 结果 | 证据与范围 |
| --- | --- | --- |
| `PYTHONPATH=services/integration/c07 python3 -m unittest discover -s services/integration/c07/tests -v` | PASS，45项，退出0 | [实际输出](tests-2026-11-09.txt)；本地协议替身与可信Git合成对象，增加D03原生适配正反例 |
| D03已审生成器生成固定数据；C07原生清单/对象复制/fsck/commit类型检查 | PASS | [兼容结果](d03-compatibility-2026-11-09.json)；89案例/250对象，原生清单摘要一致，无网络/样例脚本执行 |
| `python3 docs/acceptance/evidence/T-C07/check_static.py` | 见本次输出 | [静态报告](verification-2026-11-09.json)；Schema/链接/SC映射/产物/依赖SHA及源码摘要 |
| `PYTHONPATH=services/integration/c07 python3 -m boundary_probe coverage --report docs/acceptance/evidence/T-C07/coverage.json` | BLOCKED，退出2（预期） | [覆盖报告](coverage.json)；37真实案例NOT_RUN，21入口NOT_PROVEN_KEEP_CLOSED，production_authorization=false |
| 真实目标首写/HTTP/SSH/Web/API/merge/导入、管理员旁路、hook生命周期、候选与最终ref锁内CAS | NOT_RUN | 等待B04真实隔离和D复核、专用C07目标/受审通信及服务端仪表；B04当前offline固定探针不含网络/仓库输入；替身不证明Gitea扩展点 |
| B/D对当前被测SHA的非作者评审 | NOT_RUN | 作者不冒签其他任务授权或人工批准 |

探针运行及45项测试仅用标准库；静态检查使用本机已有jsonschema，没有新增安装依赖或启动平台/扫描/模型/CI。[探针说明](../../../../services/integration/c07/README.md)、[实验协议](../../../contracts/c07-experiment/README.md)、[B联动方案](../../../contracts/c07-experiment/platform-coordination.md)说明可执行首五例与同名状态观察及其限制，其余入口需目标输入后由C AI继续适配。

implementation_ready=true，integration_ready=false，acceptance_ready=false。保留[Draft PR #14](https://github.com/herspacefly/LuoJiaKaiYuan/pull/14)；未证明任何入口安全可用，KEEP_CLOSED是平台要求，不是已实施配置。B需提供B04真实隔离/D复核、专用普通writer与目标安全注入位置、可信接收轨迹及锁内暂停点，C AI负责全部后续适配、执行与修复；D03无需重做。无真实失败证据前也不武断认定底座不可行。

原生Git HTTPS仍因缺认证退出128；已认证GitHub连接器读写可用，以真实远端父提交正常merge更新公开任务分支，不推本地导入历史、不强推、不自批自合。原副本/未跟踪快照与历史证据保留。C02已合入且重新核验44项测试和报告绑定源码摘要通过，本次没有重新运行其真实实例，也未将较旧本地C02改动覆盖远端。

## 2026-11-08历史快照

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
