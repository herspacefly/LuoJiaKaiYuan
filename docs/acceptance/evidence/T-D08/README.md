# T-D08 本轮受限演示验收证据

2026-11-14（Asia/Shanghai），D角色AI协助JJLR7。**本轮固定无害单服务器D08演示通过**。受验运行源码 `18051ca5d9d92ff7c1575f6db294951c025167d7`，原分支 `codex/T-D08-JJLR7-controlled-secrets` / [PR #21](https://github.com/herspacefly/LuoJiaKaiYuan/pull/21)。用户明确接受作者严格技术自查，见 [授权](configuration-authorization.md) 与 [自查](technical-self-check.md)；保留原作者自查记录。后续用户已另行授权本次PR审查、修复、合并与精确清理，见 [本次review](review.md)。PR #21 已Squash合并为`83ee87a`，D08任务分支已精确删除；[发布/清理记录](publication.json)。

完整产品、生产、任意上传、正式接收/最终ref/合并许可不在此完成声明。未实现B08/C08，平台维护入口未开放。secret/SAST/SCA/恶意包/AI分别独立；此处仅验secret及对应执行分项。

## 环境与不可变绑定

| 对象 | 本次实际值与证据 |
| --- | --- |
| 本地 | WSL / Python3.12.3 / Git2.43.0；运行代码无新Python依赖，静态检查复用jsonschema4.10.3 |
| 服务器 | Workbench指定实例；root控制面，已有venv Python3.12.16；系统Python3.6未替换 |
| 专用执行面 | Docker29.9.3、cgroup v1、daemon `8c298ed1-2c1c-4681-80df-0564c5a3e3ad`，`/var/lib/luojia-b04`，私有containerd/socket/namespace；[准备回执](runtime-preparation.json) |
| 扫描工具 | Gitleaks8.30.1；源码83d9cd6；官方包SHA256 `551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb`，二进制 `88f91962aa2f93ac6ab281d553b9e125f5197bbbce38f9f2437f7299c32e5509`；[准备记录](tool-preparation.json)、[规则/工具锁](../../../../services/scanner/luojia_scanner/profiles/profile.lock.json) |
| 镜像 | `sha256:a9816b61fbfcb3176e9c0fd8e2085b4d9f01698c30e28d1b8677eefce272b5ae`；在专用daemon用B04锁定基础内容ID4076016离线构建；无网络依赖安装 |
| 包摘要 | `cc3cf9225372b95d878a8cab8b0e6c3b7c61595d49ff844089ab87ce80cd0873`，绑定72个固定case、源码、工具/规则及输入字节；运行目录 `/opt/luojia/d08-18051ca` |
| 输入/权限 | D03原始50条native样例；其固定blob/marker的受控D08派生历史/ref/tag及有界故障仪表另记，派生OID不冒称D03原始OID。不checkout/运行仓库脚本、依赖或hook；不接未知上传。 |

## 命令、结果与实际证据

所有命令由本任务AI实际运行。命令从项目根执行，服务器命令在上述D08目录由现有venv Python运行。

| 命令/操作 | 实际结果 | 类型/证据 |
| --- | --- | --- |
| `PYTHONPATH=services/scanner python3 -m unittest discover -s services/scanner/tests -v` | 42项PASS | 本地合成/工具与进程替身：[service-tests.txt](service-tests.txt) |
| `python3 -m unittest discover -s infra/scanner/tests -v` | 31项PASS | 控制器/worker/prepare显式Docker/工具替身：[container-unit-tests.txt](container-unit-tests.txt) |
| `python3 -m unittest discover -s tests/regression/secret_scanning -v` | 3项PASS | D03字节通路，不冒称原生扫描：[d03-protocol-tests.txt](d03-protocol-tests.txt) |
| `python3 -m unittest discover -s infra/runner/tests -v` | 118项PASS | 本次B04源码回归：[b04-regression-tests.txt](b04-regression-tests.txt)；合计194项本地检查 |
| `python3 infra/scanner/prepare.py infra/scanner/.local/context-batch` | 源码/固定清单核对，72case封存 | 准备，无工具执行；对应源码与包摘要见准备回执 |
| Workbench：`python infra/scanner/demo.py prepare --report infra/scanner/.local/preparation.json` | 实际离线构建/激活、DB与管理监听控制面TCP正控 | 部署：[runtime-preparation.json](runtime-preparation.json) |
| Workbench：`python infra/scanner/demo.py suite --report infra/scanner/.local/real-suite.json` | exit0 / ok=true / 74条执行满足预期 | 真实容器、原生Gitleaks、故障与恢复：[real-suite.json](real-suite.json) |
| `python3 services/scanner/check.py`、AST/链接、`git diff --check`、`git diff --cached --check` | PASS | [static-report.json](static-report.json)、[PROGRESS](../../../planning/ai-handoffs/T-D08/PROGRESS.md) |
| Workbench精确清理旧任务部署/镜像/传输包后再查 | 作业容器0、paused=false、平台三服务仍健康 | [server-cleanup.json](server-cleanup.json) |

74条执行：72次worker成功返回结果（其中7条扫描故障按预期failed/partial/unknown），1次墙钟timed_out、1次取消；策略为34 pass、31 block、7 unknown、2 deny，**不是74次绿色放行**。另有真实容器的清理失败与原B04接管孤儿两项操作记录。

## 本轮验收分项

| 分项 | 本次实际观测与结论 |
| --- | --- |
| AC-SCAN 原生七规则 | D03 50样例全部实际运行：20正例阻断、30负例无对应发现，含10个相同正例加ignore/allowlist配置仍命中；不以测试marker替代原生规则。PASS |
| AC-PUSH / SC-04、05、08 的D08扫描决策 | 中间提交删除/重命名、跨ref、新branch/新附注tag、多ref、首扫/增量/规则重扫/reconcile全部符合预期。仅扫描决策与输入协议分项PASS；未声称正式Gitea refs接收已接线。 |
| 规则更新 / SC-12 | 正式七规则下D03 marker历史无命中；独立demo更新配置新增测试规则后实际重扫发现，同一历史对象仍覆盖。旧profile报告被拒绝。PASS；测试规则未进入正式七规则。 |
| 缺规则/对象/超限/工具/超时 | RULE_INTEGRITY、MISSING_OBJECT、OBJECT_LIMIT、TOOL_UNAVAILABLE、TOOL_FAILED及两种TIMEOUT均failed/partial/unknown，不放行。含实际Gitleaks错误配置退出与实际子进程超时终止，另有内部零预算拒绝，分别记录。PASS |
| 报告通路/绑定 | 已验证作业外固定image/源码/packet/profile及覆盖，脱敏stdout有界，不复制原始工具日志。基于**实际报告的篡改副本**验证错绑定、过期、不可信producer、旧规则拒绝；这属于消费者协议负例，不冒称真实恶意worker身份攻击。PASS |
| AC-ISO 对应D08分项 | 每轮实际inspect核对只读root/UID65532/0.5CPU/256MiB/64PID/有界tmpfs/seccomp/NNP/no mounts/network none；worker验证只读输入、前作业标记不存在、DB/管理/元数据/公网四类TCP均拒绝、敏感路径不可访问。控制面DB/管理正控可达。PASS |
| 生命周期 | 每次全新环境、销毁后无容器残留；真实取消和2秒有界sleep墙钟超时均销毁；正常作业内部8秒/外部10秒预算未放宽。PASS |
| 清理失败/恢复 | 真实已结束容器 + **仅rm命令返回失败的明确控制面注入**：paused持久化，新作业被拒；恢复后精确回收并解除暂停。不是daemon真实宕机。PASS |
| 孤儿回收 | 创建真实D08停止容器，由新建的**原B04控制器实例**识别同一执行池归属并精确回收；不是宿主或Docker daemon重启实验。之后真实扫描复查通过。PASS |
| 平台与清理 | 平台三个容器ID/image/健康不变，作业容器0、共享暂停已清除；未修改原平台/B04配置、保护或权限。PASS |

未做CPU/内存破坏性压力、逃逸、任意上传执行、完整AC-ISO或生产供应链验收；这些不属于本轮D08待办。原生扫描不联网验证密钥有效性或自动撤销供应商凭据。上游dir对部分不可读/二进制文件可能skip，本结论仅限当前已验证可读的固定文本输入，不将0发现扩展为任意历史清洁。

## 发现、修复与保留

首次c77bf9f逐对象启动Gitleaks在`native-cross-ref`触发10秒超时，真实结果/清理保留于 [real-first-run-timeout.json](real-first-run-timeout.json)，不是当前通过证据。修复为一次dir扫描私有目录中的独立OID只读文本文件，严格映射File；未增加预算、未删历史/测试。另修复EACCES检查、失败报告元数据约束、必需工具版本、1MiB+1错误码；详细见作者自查。

临时job/原始报告/tmpfs随容器销毁，未留作业残留；已清理旧c77部署/旧镜像和两份传输包。当前D08镜像、封存源码/固定输入、activation、自查/正式证据与B04共享audit/journal为必要交付，继续保留。没有删除平台数据/卷/凭据或其他任务资源。

本次PR审查修复了干净副本依赖本机下载物的问题，本地检查由194项增至196项；详细复现、修复和验证见 [review.md](review.md)、[新容器测试日志](review-container-tests.txt)。服务器复跑沿用原封存运行源码与镜像，具体见 [本次真实复跑](review-real-suite.json)。

本轮未完成项：无。下一角色接口及部署维护命令见 [infra/scanner](../../../../infra/scanner/README.md)；三份交接见 [handoff](../../../planning/ai-handoffs/T-D08/handoff.json)。B08/C08后续必须另行证明正式接收与最终ref/许可，不因本任务Done开放入口。
