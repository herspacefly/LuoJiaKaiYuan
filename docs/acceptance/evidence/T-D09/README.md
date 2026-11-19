# T-D09 安全组合回归

日期：2026-11-19（Asia/Shanghai）。操作者：D / 汪梦琪（JJLR7）的任务 AI；非作者独立评审尚未取得。**本地实现已交付；真实门禁复验受阻，T-D09 未 Done。** 范围为单服务器、固定受审无害输入，不代表生产、任意上传代码或完整产品验收。

## 源码、依赖与修复

本地回归源码为 `db3c514cce15961576be5d52d0ccaa8274a0d459`；真实举报/ACL 回归源码为 `2eb12894478f201c305037c9b7c1a2ba012648a0`。两者所消费的 C03/C04/C09、平台文件和真实入口 `run_real.py`/`bootstrap.py` 字节相同；后一个提交只增加本地观察记录与证据检查。`local-verified.json`、`real/source-manifest.json` 和 `real/moderation.json` 各自保留实际 SHA/源码摘要；检查器核对原提交及当前实际消费者，不把两个整棵树称作完全相同。工作区已有 c.md/d.md 修改未纳入本任务，故本地报告 source_dirty=true；所列受测源码均逐文件匹配记录提交。

开发前置 A05/D01/C01、联调前置 C08/D02/D04/C09 及 B08/D05/D08 的交接已核对，见 [dependencies.json](dependencies.json)。开发基线为 `feaad04`，本次 merge 同步公共基线 `9d7af1b`。前置 Done 仅采用其明示演示范围，本任务不能继承其真实 PASS 或独立评审。

发现并修复 C08 缺陷：四个任务/报告虽然不同，复用同一容器身份仍可取得合并许可。修复前实际结果见 [identity-reproduction.json](identity-reproduction.json)，`permit_issued=true`；修复后 [identity-fixed.json](identity-fixed.json) 为 `RUNTIME_IDENTITY_REUSED`、`permit_issued=false`。全程是可信合成台账/执行器替身，没有执行作业。

最小跨模块变更仅为 `services/integration/c08/c08/native.py` 与 `services/integration/c08/tests/test_native.py`：入账与使用时查询重复容器身份；正控每任务生成独立身份。新增 D09 回归验证许可签发后出现重复身份也拒绝，恢复原状态不能重用已烧毁许可。没有数据库迁移、公共请求/响应字段或部署配置变化。授权见 [authorization.md](authorization.md)。[原补丁](C08-runtime-identity.patch)保留为历史，不应对现代码重复应用。

## 实际命令与结果

| 类型/命令 | 实际结果 | 证据 |
| --- | --- | --- |
| `.local/d09-venv/bin/python tests/integration/security_bypass/run_local.py --report docs/acceptance/evidence/T-D09/local-verified.json` | PASS，32 项，无跳过；70 条实际服务错误/HTTP/门禁/ref/并发观察 | [JSON](local-verified.json)、[日志](local-verified.txt) |
| `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=services/integration/c08:services/integration/c04:services/integration/c03:services/integration .local/d09-venv/bin/python -m unittest discover -s services/integration/c08/tests -v` | PASS，71 项 C08 回归；服务字节与本地最终源码相同 | [日志](c08-fixed.txt) |
| `.local/d09-venv/bin/python tests/integration/security_bypass/reproduce_identity.py --report docs/acceptance/evidence/T-D09/identity-fixed.json` | PASS，明确拒绝复用身份，未签许可；不是实际 CI | [报告](identity-fixed.json) |
| `workbench upload .local/d09-current.bundle /tmp/luojia-d09-source-2eb1289.bundle -i i-bp1cgu6q2xx1uelxxn18`；上传并执行 [replay_remote.py](replay_remote.py) | 创建 root 私有源码副本与检查 venv，按既有 C08 real/check 哈希锁安装依赖；不修改现役配置 | [执行命令、时间和退出码](real/execution.json) |
| 上述 venv 的 `python <私有副本>/tests/integration/security_bypass/run_real.py --allow-disposable-write --suite moderation --report /tmp/luojia-d09-2eb1289/moderation.json` | PASS，136 项真实 Gitea 28.3.0/PostgreSQL/Caddy/OAuth/HTTPS/Git HTTP/SSH/ACL 检查；其中扫描报告内容明确为合成 | [真实原件](real/moderation.json)、[调用回执](real/moderation.invocation.json) |
| `gate-confirmed`、`gate-unknown` | NOT_RUN/null；专用执行盘可用241233920 bytes，要求268435456 bytes，作业未启动 | [执行前置](real/preflight.json)、[逐套件记录](real/execution.json) |
| `.local/d09-venv/bin/python tests/integration/security_bypass/check_delivery.py --self-test --report docs/acceptance/evidence/T-D09/delivery-check.json` | PASS，完整性/源码/32例覆盖、136真实例、4个损坏证据反例拒绝；integration_ready=false、acceptance_ready=false | [报告](delivery-check.json) |

本地解释器为 Python3.12，控制面测试依赖复用 C08 的 `requirements-real.lock`/`requirements-check.lock`，未增加共享依赖或锁文件。真实镜像摘要和资源限制见 moderation.json 的 images/runtime。只在团队指定 ECS `i-bp1cgu6q2xx1uelxxn18` 上新建一次性测试实例，端口绑定回环；测试使用自建临时角色和 README 数据，没有公网/第三方测试、真实管理员权限借用、恶意代码或压力实验。依赖下载只用于控制面检查 venv，不在输入仓库安装/执行代码。

## 覆盖与真实限制

[32例清单](../../../../tests/fixtures/security_bypass/cases.json)覆盖：同名状态/缺失报告、workflow/profile/规则变化、旧 head/base/工件及回到旧 SHA、旧证明和 worker/评审者撤权、跨库/缓存报告、过期结果、权限差异、清理失败及残留、容器身份复用、举报/恢复决策及锁、未受审仓库/提交/workflow/fork/触发器/action/image/缓存/工件准入和重放。非成功状态矩阵含 queued/running/failed/cancelled/timed_out/skipped/unknown。D09-14 与 D09-31 使用真实本地 Git 签名/ref事务；其他执行器、身份和情报为明确替身，不是实际 CI 或扫描。

真实 moderation 原件逐入口记录 baseline/restricted/restored 的 Web/raw/archive/API/Git HTTP/SSH/报告 ACL 状态及拒绝；限制后原有写/读身份不能分发，恢复核对原 ACL，私库猜测、跨工单、CSRF、缺角色和过期决定均有反例。结果、清理与原平台保留分开记录。真实 C08 状态伪造、规则/workflow 写请求、最终 ref/合并正反例、四类真实检查和不确认合并场景本次仍 NOT_RUN；不能用此前 C08/A07 原件或32个本地例代填。

## 清理、历史与后续操作

本次临时项目 `luojia-c02-ba2d70c5c3b5` 的实际名称以 moderation.json.project 为准；finally 已核对容器、卷、网络无残留，临时账号/会话目录随数据清理。原三个平台容器集合不变、执行池为空，见 [后查](real/postflight.json)。控制面 root 私有源码副本与 venv 位于 `/tmp/luojia-c08-native-d09-2eb1289`、`/tmp/luojia-d09-2eb1289`，保留供未完成 gate 回放接续；不含需复用的测试身份。原始私有日志不提交；已脱敏原件已下载。开工已有的旧 e69cb7c 临时 bundle/launcher 保留，未擅自清理。

`local-results.json`、local-tests.txt、history/ 和 identity-reproduction.json 保留原失败/隔离补丁结果，均为历史；当前通过以 local-verified.json 为准。中间重复试跑无新增发现的报告已移除，不删除失败测试或改变通过判据。

剩余两项：

1. **B 的专用执行盘空间**：在不删除他人数据或共享镜像、不改运行时配置的前提下，由 B 提供至少256MiB可用空间的获准演示执行条件；若需要清理共享资源或扩容，B 先给具体对象与所需授权。随后本任务 AI 重新导出当前提交，使用仍有效的已登记官方情报；在两个干净私有副本串行运行 gate-confirmed / gate-unknown，核对四类报告、正式ref/PR、拒绝、nonce销毁及残留，更新同一 PR。
2. **独立评审**：A 协调非作者 C/B/安全评审者检查最小 C08 修复、32例与真实原件、未运行范围，给出绑定最终 SHA 的实际意见。作者不代签；有问题由本任务 AI 修复并复验。

当前分层：implementation_ready=true、integration_ready=false、acceptance_ready=false。已正常推送分支 `codex/T-D09-JJLR7-security-bypass`，真实 [Draft PR #41](https://github.com/herspacefly/LuoJiaKaiYuan/pull/41)；三份交接以 [handoff.json](../../../planning/ai-handoffs/T-D09/handoff.json)为准。后续角色接入无新 API/迁移/配置，只需上述执行条件与评审。
