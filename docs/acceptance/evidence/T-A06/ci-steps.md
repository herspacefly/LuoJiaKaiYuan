# T-A06 CI 演示与证据步骤

只复用 B04/B05 已受审的固定无害演练，不向原平台开放 Actions 或用户写入口。代码、工具、工作流与原始材料的允许摘要见 [approved-fixtures.json](approved-fixtures.json)。v1历史清单保持不变；v2的 `current_revision` 仅接受本任务独审的 suite 差异，A06当轮源码审核见 [review-final-source.json](review-final-source.json)。本清单不改变 M2 的正式六项前置，B05 是 CI 展示的技术条件。

## 开始条件和两个模式

[B04 交接](../../../planning/ai-handoffs/T-B04/handoff.json)记录共机专用运行时、固定基础探针、零残留与非作者技术复核；[B05 交接](../../../planning/ai-handoffs/T-B05/handoff.json)记录官方 Runner 6.0.0、Gitea 28.3.0 和固定样例。两者只在各自受限范围 Done；人类 D 签署未执行，不能把 AI 技术复核写成人类批准。

默认命令只核对已有材料，报告 `mode=archived_evidence_audit`、`current_ci_execution=NOT_RUN`：

```bash
python3 docs/acceptance/evidence/T-A06/ci_demo.py --report docs/acceptance/evidence/T-A06/ci-archive-audit.json
```

它检查源文件摘要、真实原始报告、独立复核、六场景、排队/离线、日志/精确 SHA、身份撤销及最终销毁。`result=PASS` 只表示此次材料核验通过，不代表本次重新执行 CI，也不代表当前页面可访问。B05 演练结束已销毁临时实例，报告内 URL 是历史页面对象。

本次真实复跑先按[服务器约定](../../../governance/server-access.md)取得 Workbench 会话。先只读核对原平台三个容器的身份/健康、B04 专用 daemon 与 containerd 的地址/数据根、三个单元 active、无 pause、无他人活跃作业、资源余量和固定运行文件摘要。代码变化、未知来源或残留/暂停须先处理，不在平台宿主运行上传代码。

## 真实执行入口

B05 [操作手册](../../../../infra/runner/actions.md)定义运行入口、安装锁与安全边界。复用服务器已存在且摘要匹配的 `/opt/luojia/b05-demo`，不复制开发机凭据、不改原平台配置。控制面只执行受审套件；它建立回环临时 Gitea，生成固定源码/工作流的新候选，准入后让 B04 为每作业创建独立容器和 tmpfs。原生 Runner 的 host step 只有固定桥接命令。

仓库根目录的采集器先保存准入现场，再只启动一次后台执行，短时只读查询状态；输出目录须不存在。它顺序调用服务器现有的 `actions_suite.py --report <新目录>/suite.json` 与 `collect_server.py --suite-report ... --output <新目录>/after.json`，不由传输 CLI 的退出状态推测远端退出码。

```bash
python3 docs/acceptance/evidence/T-A06/collect_ci.py --allow-disposable-write --output-dir docs/acceptance/evidence/T-A06/runs/new-ci
```

采集连接未知时先保留 FAIL 收据，不再次启动。只读查看收据中的精确 `remote_output_directory`，核对该目录的 `launch.json`、`status.json`、脱敏 suite/after、受审源摘要与时间链；缺完成状态仍 NOT_RUN，不杀其他任务或抹掉原失败。本次 [恢复收据](runs/ci-release-collected/ci-collection.json)绑定原 FAIL、同一 PID 的完成记录、原始开始/结束和新采集时间，明确 `resubmitted=false`。

若旧任务私有 venv 被清理，使用手册已有固定 wheel 和离线安装器在任务私有路径恢复；不改系统/共享 Python，不联网运行仓库安装脚本。源字节变化必须先审查更新来源与独立绑定，不能将旧许可直接用于新代码。

## 同一组样例必须展示什么

| 场景 | 固定样例 | 执行状态 | 清理状态 | 原生 Actions | 演示策略 |
| --- | --- | --- | --- | --- | --- |
| push 成功 | success | succeeded / 0 | clean / residue=false | success | pass |
| push 故意失败 | failure | failed / 1 | clean / residue=false | failure | deny |
| 超时 | sleep，B04 五秒预算 | timed_out | clean / residue=false | failure | deny |
| 取消 | sleep，就绪后取消 | cancelled | clean / residue=false | cancelled | deny |
| 清理故障 | success，可信控制面拒绝一次精确删除 | succeeded / 0 | failed | failure | deny，暂停并拒绝新作业 |
| PR 成功 | pull-request 工作流 | succeeded / 0 | clean / residue=false | success | pass |

每例取 `binding.head_sha`，核对 `workflow_commit`、`native_run.head_sha`、`native_job.head_sha` 全相等；页面地址取 `native_run.html_url`，绑定同仓库与 run ID。原生日志须包含精确 SHA；取消时客户端先退出，日志可能没有 environment ID，可信控制报告仍必须记录环境与销毁。不能把原生 failure 改写成原生 timed_out，也不能把故意失败描述为测试套件失败。

还须看到：两个 job 同时 queued；每个 ephemeral Runner 上线前 offline；未知 SHA 与改写工作流在执行容器创建前被拒；八个旧 Runner 身份被服务端明确拒绝；六个环境 ID 各不相同；后续环境看不到前一个标记；容器内无凭据、宿主 socket 或平台目录。清理故障保留原始失败后，核对暂停期间新作业 REFUSED，再精确回收同一环境；最终无专用容器/卷或临时 Gitea 残留，原平台身份与健康不变。

## 本次采集与导入

只从刚才受审执行入口的可信控制面采集报告，先脱敏，再保存到本目录。不得接受用户仓库、job 工件或第三方上传的同形 JSON 作为来源。保留 Workbench 实际命令、退出码、开始/结束时间和传输对象；对本次运行文件摘要独立比较。

`ta06-ci-collection-v1` receipt 记录以下字段：

- `transport=workbench`；`source_commit` 为 B05 上游源码 SHA `78068bc6e74f6305e04330055302fc5534b83478`；v2当前 `source_revision` 与 `source_manifest_sha256` 另行绑定受审修复，不能将上游SHA声称为当前修改后字节。
- `command_or_step` 含实际 `actions_suite.py --report ...` 和 `collect_server.py --suite-report ... --output ...`；`suite_exit_code`、`after_exit_code` 均保留实际值。
- `suite_report_sha256`、`after_report_sha256` 为刚采集文件的 SHA256；`runtime_source_files` 为独立核对的 13 份运行字节摘要。
- `started_at_utc`、`collected_at_utc` 用真实 `Z` 时间；必须开始 ≤ suite 完成 ≤ after 采集 ≤ 传输完成 ≤ 当前时间，且开始距核验不超过 24 小时。超期须重新执行并采集本轮必需结果，不把旧报告改日期。

receipt 是操作者的审计记录，不是加密签名或授权凭据。核验器检查来源链的一致性；操作者仍需保证实际通过 Workbench 从可信控制面采集。新候选 SHA 可以不同于历史 SHA，因为由同字节、同工作流的受审生成器创建并逐项准入；它不能来自任意上传仓库。

```bash
python3 docs/acceptance/evidence/T-A06/ci_demo.py \
  --suite-report docs/acceptance/evidence/T-A06/ci-real-results.json \
  --after-report docs/acceptance/evidence/T-A06/ci-server-after.json \
  --collection-receipt docs/acceptance/evidence/T-A06/ci-collection.json \
  --report docs/acceptance/evidence/T-A06/ci-audit.json
```

通过时模式为 `this_run_control_plane_report_audit`，`current_ci_execution=PASS` 仅表示本次固定样例原始结果和来源链通过核验。页面已随临时实例销毁，不记为常驻演示站。执行与销毁状态各自保留；必需结果缺失、过期、源字节变化、覆盖不足或清理失败不放行。

## 本次最终恢复窗口

最终suite/after均exit0，六执行和两准入反例通过，完成于 `2026-11-15T14:31:00Z`。准入环境 [environment-verified.json](environment-verified.json) 的 `phase=pre_execution`，时间取原 before 文件在 `14:29:35.382803Z` 的实际写入mtime并绑定其摘要；结束状态另由 [ci-after.json](runs/ci-release-collected/ci-after.json) 证明。另一任务的C04实例在14:33:46启动，原现场保留，不视为本次残留，不声称当下共享主机全局空闲。

[最终audit](runs/ci-release-collected/ci-audit.json)和 [acceptance.json](acceptance.json)逐项核对，原失败不改绿。[cleanup-verified.json](cleanup-verified.json)只查询本任务精确项目和CI实例/专网，未删除其他任务。可信临时Gitea控制面使用专用loopback ingress桥；job仍位于B04专用daemon，network=none，无平台凭据/socket。

## 后续接口和未运行范围

CI 内 secret/SAST/SCA/恶意包及 AI 均为 `NOT_RUN`。已完成 D08 的独立扫描证据不能代填本工作流扫描状态。`trusted_luojia_ci=NOT_ISSUED`，未完成 C08 不宣传可信合并通过；完整 AC-CI 仍由 D04/C08 对应任务回归。AI 未配置供应商、预算和发送范围时不调用模型。

D04 复用原生 run/job/log、环境、撤销与清理材料做完整身份/网络/跨作业回归；C04/C08 从可信控制面接仓库/精确 SHA/workflow/payload/镜像摘要与分离状态。发现运行模块问题应定位到 `infra/runner/actions_suite.py`、`actions_demo.py`、`actions_rpc.py`、`actions_policy.py`、`actions_samples.py` 或 B04 `lifecycle.py` 的具体复现。授权内配套修复由本任务AI承担；不重写执行后端或替 B/D 宣称完成。
