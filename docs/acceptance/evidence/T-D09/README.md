# T-D09 安全组合回归

2026-11-19（Asia/Shanghai），D / 汪梦琪（JJLR7）的任务 AI。**PR #41 保持 Draft，T-D09 未通过验收、未 Done。** 本轮指定实例的专用执行盘仍不足256MiB，两套真实门禁未运行；独立评审尚未取得。原三份交接见 [handoff.json](../../../planning/ai-handoffs/T-D09/handoff.json)。本轮仅单服务器、固定受审无害样例，不代表生产或任意上传代码安全。

## 本轮状态与执行源码

本次续办的实际受测源码为 `90138139edfc4deb766f2d11d8810dbcc02ecef2`，在原分支 `codex/T-D09-JJLR7-security-bypass` 正常推送后执行。后续证据/交接提交不改变受测源码；PR最终候选SHA和评审请求由PR时间线记录，不为包含交接自身而循环生成源码SHA。用户已有 c.md/d.md 改动保留，未纳入任务。

| 本次检查 | 实际结果 | 原件 |
| --- | --- | --- |
| D09 组合回归 | PASS，32项，70条拒绝/HTTP/ref观察；执行身份为替身，D09-14/31为本地真实Git | [报告](runs/9013813/local.json)、[日志](runs/9013813/local.txt) |
| C08 服务内回归 | PASS，71项 | [日志](runs/9013813/c08.txt) |
| PostgreSQL执行器守卫 | PASS，4项；拒绝非root、非私有/错误目录、符号链接、脏源码；验证受审bootstrap的独立副本 | [日志](runs/9013813/postgres-guards.txt) |
| 真实PostgreSQL组件 | PASS，3项，身份唯一性查询实际执行48次；PostgreSQL17.11，integration角色非超级用户 | [报告](runs/9013813/postgres.json)、[命令/退出码/摘要](runs/9013813/independent-invocation.json) |
| 官方情报固定摘要和时效 | PASS，两份登记快照匹配，源时间未改、未联网刷新；有效至2026-11-21T00:42:03.954050+00:00 | [元数据检查](runs/9013813/intelligence-check.json) |
| 本轮来源/清理/报告完整性 | PASS，核对实际提交及当前逐文件摘要、报告摘要和完整用例数；不是验收批准 | [检查](runs/9013813/evidence-final.json) |
| gate-confirmed / gate-unknown | NOT_RUN，退出码null，门禁作业未启动；空间241233920 bytes < 268435456 bytes | [前查](runs/9013813/preflight.json)、[调用记录](runs/9013813/independent-invocation.json)、[后查](runs/9013813/postflight.json) |
| 非作者独立评审 | PENDING；请求/实际意见以最终PR候选SHA的时间线为准，作者不代签 | [PR #41](https://github.com/herspacefly/LuoJiaKaiYuan/pull/41) |

本地报告的scope文字沿用旧D09-14说明；实际D09-31也使用真实临时Git，具体以逐例测试和ref观察为准。

3项数据库组件检查分别为：四个独立身份正控、多个任务复用容器身份被拒、许可签发后发现身份复用即烧毁许可且不能重放。它们执行真实SQL，但Gitea身份、worker/daemon、报告和合并适配器均为明确替身；`real_gate=NOT_RUN`，没有真实平台ref变更。不能用这3项或之前的136项举报/ACL替代两套真实门禁。

## 变更与实际命令

原缺陷：四个不同任务/报告复用同一容器ID仍可签许可，见 [修复前](identity-reproduction.json)。最小跨模块修复仅涉及 `services/integration/c08/c08/native.py` 和 `services/integration/c08/tests/test_native.py`：入账和使用时拒绝跨任务容器身份复用，正控按任务生成独立身份。授权见 [authorization.md](authorization.md)，[原补丁](C08-runtime-identity.patch)仅为历史，不重复应用。无公共接口字段、数据库迁移、依赖锁或现役平台配置变化。

本次新增 `tests/integration/security_bypass/run_postgres.py` 与 `verify_postgres_guards.py`。仅使用现有锁定PG镜像和B02受审初始化脚本，新建内部网络和tmpfs数据库，512MiB/96PID、非特权、只读根、无宿主端口发布；用临时integration身份连接自己的数据库。控制器不接受外部数据库URL/现成凭据，作业、扫描器和上传代码均未执行。

首次组件检查（2fe2c11）在就绪阶段FAIL；改内部直连后的50e682f仍FAIL，均未执行唯一性查询，cleanup PASS。只读核实两份源码中的初始化脚本为root:root/0700，容器UID1000不可读。9013813将精确受审脚本复制到本次私有临时目录、设为1000:1000/0500再只读挂载，未改现役文件、数据库权限或门禁阈值；3项真实SQL检查随后通过。两次失败完整保留于 [2fe2c11](runs/2fe2c11/postgres.json)、[50e682f](runs/50e682f/postgres.json)，未把失败改写为PASS。

从根目录实际运行：

```bash
.local/d09-venv/bin/python tests/integration/security_bypass/run_local.py --report docs/acceptance/evidence/T-D09/runs/9013813/local.json
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=services/integration/c08:services/integration/c04:services/integration/c03:services/integration .local/d09-venv/bin/python -m unittest discover -s services/integration/c08/tests -v
.local/d09-venv/bin/python tests/integration/security_bypass/verify_postgres_guards.py -v
.local/d09-venv/bin/python docs/acceptance/evidence/T-D09/runs/9013813/verify_evidence.py --report docs/acceptance/evidence/T-D09/runs/9013813/evidence-final.json
```

真实组件在指定ECS `i-bp1cgu6q2xx1uelxxn18` 通过Workbench上传bundle，clone到root私有的 `/tmp/luojia-c08-native-d09-9013813-postgres`，核对干净HEAD及现有锁文件后执行：

```bash
/tmp/luojia-d09-2eb1289/.venv/bin/python /tmp/luojia-c08-native-d09-9013813-postgres/tests/integration/security_bypass/run_postgres.py --allow-disposable-write --report /tmp/luojia-d09-9013813/postgres.json
```

精确控制脚本为 [launch.py](runs/9013813/launch.py)，时间、实际命令、退出码和报告SHA-256在调用记录中。复用已按C08 `requirements-real.lock`/`requirements-check.lock`安装的root私有venv，并核对锁文件字节；未新装项目依赖。报告含实际PG镜像digest、server_version、角色、源码摘要及拒绝观察。没有公网/第三方目标测试、真实管理员身份借用、恶意代码/逃逸或压力实验。

## 资源协调、清理与剩余工作

已按用户指令向B / `qwqwq397`提交 [环境请求](https://github.com/herspacefly/LuoJiaKaiYuan/pull/41#issuecomment-7002728137)：指定专用盘仍只有241233920 bytes，差27201536 bytes达到既有256MiB前置。尚未收到满足条件的环境交接；没有清共享镜像/他人数据、降低阈值、修改现役配置或启动门禁作业。

每次数据库组件检查都由finally核对并移除自己的数据库容器、内部网络与临时凭据目录；新一轮前后原三个平台容器集合相同，专用执行池和活动验证器为空，见9013813原件。已按 [清理计划](runs/9013813/cleanup-plan.json)核对12份导出原件及3份源码SHA，清理本轮18个明确临时对象；[清理后查](runs/9013813/cleanup-report.json)核对原三个平台容器全部healthy、专用池空，空间仍241233920 bytes。Workbench上传辅助文件超时后，改用exec传递小型已审脚本；[传输辅助文件清理](runs/9013813/transport-cleanup.json)也已完成。此前2eb1289检查venv、共享镜像/数据和其他成员产物保留。不得把已清理的控制副本当作下一次最新源码。

剩余验收条件：

1. B提供满足既有256MiB空间及隔离前置的获准测试环境；需要共享清理/扩容时先列对象与授权。D09 AI随后从**当时PR最新SHA**建立两个独立、干净、root私有副本，使用仍有效的登记官方情报和原锁，串行执行 gate-confirmed / gate-unknown。私有导出的root目录保持0700；供UID1000容器读取的受审bootstrap文件需有相应只读/执行权限，不能改变原脚本字节或现役文件。
2. confirmed须核对真实Gitea/PostgreSQL、全部可信检查/审批/候选、唯一性查询、精确ref变化，以及伪状态/规则/workflow/旧候选拒绝；unknown须核对不完整结果拒绝、ref不变、nonce销毁/重放拒绝、资源清理和平台原状。当前这些实际结果均NOT_RUN，不用组件或历史证据代填。
3. 非作者C/B/安全评审者针对最终候选SHA审最小C08修复、D09回归、实际门禁原件和限制，给出真实意见。未取得意见前reviews保持pending，作者不批准、不自合；后续修复由任务AI实施并复验。

当前 implementation_ready=true、integration_ready=false、acceptance_ready=false。原分支和 [Draft PR #41](https://github.com/herspacefly/LuoJiaKaiYuan/pull/41)不变；[三份交接](../../../planning/ai-handoffs/T-D09/handoff.json)登记实际检查和负责角色。

## 历史证据边界

`local-verified.json` 是db3c514的32项历史检查，`real/` 是2eb1289的136项真实举报/ACL与两项门禁NOT_RUN，均未覆盖或冒充本轮结果。`local-results.json`、identity-reproduction.json、history/、runs/af3d43e、runs/2fe2c11和runs/50e682f保留各自原SHA、失败/未运行和中间检查。前置交接及版本快照见 [dependencies.json](dependencies.json)；前置Done不自动产生本任务验收或独立批准。
