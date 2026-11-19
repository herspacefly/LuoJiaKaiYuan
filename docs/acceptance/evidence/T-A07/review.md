# T-A07 非作者 AI 独立评审

评审者：`/root/a07_review`，由负责人在本轮明确选择“启动独立 AI agent 审查并修复其发现”后启动的独立评审代理。日期：2026-11-19（Asia/Shanghai）。评审者没有编写受审实现或执行服务器动态测试，没有代签人类领域意见、GitHub APPROVE 或合并授权。

**整体决定：pending。** 下述代码与证据分项已经实际审查；本任务完整 D04、B08、D05 当次原件及最终交接仍须汇总复核，不能把分项意见当作 M3 已退出。

## 审查发现与修复复核

1. **已解决：材料检查器曾能错误产生阶段通过。** 初版 `check_audit.inspect` 只读取外层自报结果和摘要。评审者在临时合成材料中将原始正文改为 `result=FAIL`、`cleanup=failed` 和另一源码 SHA，同步文件摘要，保留外层 PASS 与不同评审者记录，实际复现了 `stage_decision=PASS/acceptance_ready=true`。这不是实际平台报告，而是证明错误路径的无害反例。修复后的工具仅返回材料完整性和 `review_inputs`，始终为 `stage_decision=NOT_EVALUATED`，不再含 `acceptance_ready` 或 `--require-acceptance`。正式阶段结论仍由原始报告语义及真实独立评审决定。受审 `check_audit.py` SHA-256 为 `1c7cf9b7d65436e042f8df88e1a921499e22fd3111e389aaab4ec07d527ca515`；11 项回归实际通过，包含 FAIL 正文不能生成验收通过的反例。
2. **已解决：D04 清理替身遗漏新状态字段。** 基线 `feaad04bc9fd19b14686b9600a55e15b31041886` 的 D04 手工夹具绕开 `Fixture.__init__`，未初始化 C08 新增的 `repository_read_only`。原 115 项检查出现 14 个子项错误。修复仅补测试状态，不给生产检查添加宽松默认值，不删除归属、挂载或残留断言。原失败与提议补丁验证分别保留，不将它们改成同一份 PASS。
3. **已解决：D04 真实入口加载历史 Runner 导出。** 提交 `943cf0230f198485313d1b8711a65b1f0d444ab6` 改为加载脚本所在干净 Git 导出。评审者核对 `source_identity`、固定工作流生成、桥接子进程、控制器及最终清理调用：动态工作前检查 root 身份、私有 `/tmp/luojia-d04-*` 路径、干净提交和实际导入位置；路径名正则限制保留；桥接使用当前已锁定解释器。没有增加 job 挂载、凭据、网络或绕过准入。评审者独立执行当前 D04 可信单元/协议检查，116 项通过（2.679 秒）；日志原件为本次本机 `/tmp/luojia-a07-review-isolation.txt`。该结果不冒称服务器实测。
4. **已解决：环境采集器的源码口径仍指向历史部署。** 提交 `888bb82d6faad258aa4a640d0d93f367b3673f0a` 增加只读 `--runner-root`，可明确采集本次导出的 Runner、工具及源码摘要，不再把历史部署摘要冒充新导出。该参数只改变所读源目录，没有增加执行能力或改变现役配置。
5. **已解决：当前私有导出凭据路径被有界探针拒绝。** 提交 `984350b65f8ad968462025eb996284e2ca93b434` 的 `export_credential` 仅允许安全名字的 `/tmp/luojia-d04-*`、`.local/d04-run-<10hex>` 及 `runner-<8hex>.json` / `.config.json` 两类生成文件。探针仍只做 `os.open`/`close` 的可读性检查，不读取凭据内容；固定非 root job 身份、四类 IP/TCP 拒绝和既有 cgroup 限额检查没有放松。评审者独立运行 6 项探针输入正反例及上述 11 项审计器检查，全部通过；`job_probe.py` SHA-256 为 `8bf0155da9c34ca40573edd930e8f38f4b7cfa59d88fff1cc6041321b342f00a`。

评审者还指出：动态用例失败后不能仅凭专用 daemon 的 `ps` 为空继续调度，必须检查平台 fixture、gateway、网络、数据库及执行面的完整清理回执和原平台健康。已收到的 baseline 两组实际原件全部具有成功的相关清理回执；后续用例同样按此要求复核。失败原件不得删除或覆盖。

## Baseline 两组真实报告的独立语义复核

执行源码为 `feaad04bc9fd19b14686b9600a55e15b31041886`，原件为 [confirmed](baseline/confirmed.json)、[unknown](baseline/unknown.json)、[命令及退出记录](baseline/execution.json)和[服务器输入摘要](baseline/source-manifest.json)。评审者没有重跑服务器动态作业；实际读取正文，并在本地调用正式 `verify_platform_control.summarize` 重新计算，结果与 [semantic-validation.json](baseline/semantic-validation.json) 完全相同：152 + 153 = 305 项，W01–W12/F01–F10 合并覆盖完整。

- 每组 `ci/secret/sast/sca` 四类原生报告分别来自四个不同容器。正文、报告摘要和候选摘要相符，绑定 instance/repository/PR/head/base/candidate tree/policy；执行 succeeded、覆盖 complete、清理 confirmed。CI/secret 的供应链情报字段明确 unavailable，不被解释为供应链成功；SAST/SCA 使用独立的 fresh 漏洞及恶意包情报，不能以其中一种信号替代其他信号。
- mTLS 未认证/未登记证书被拒，四报告的旧 fence 被拒。缺许可、未知、过期、撤销 worker/评审者 ACL、移除必需证据、策略/profile 改变、错树/父关系/签名/旧 refs、锁和并发元数据反例均有实际 refs 与 PR 回读，保持拒绝或未知，不仅是一个绿色状态。
- confirmed 组最终 PR closed/merged，merge SHA、目标 SHA 与受验候选一致，许可不能重放。unknown 组记录实际引用写入后元数据未确认：请求仍 unknown、许可 burned、重放拒绝；报告没有把它改成已确认 merged。该组有后续精确外部对账，不以重新使用原许可恢复。
- 原生写入口分别覆盖 writer 与 site-admin。未覆盖路径保持关闭；维护、配置漂移和签名轮换不获得旁路。版本、镜像摘要、仓库只读封存及实际 hook 重同步/同版本重启、受限恢复检查均有正文记录。
- 两组 Gitea fixture/network、staging gateway/client network 及独立 PostgreSQL 的删除回执均成功，容器/执行清理与最终策略状态分开。报告不是生产部署证明。
- 审批身份是明确的自动化一次性测试账号，登录为 `fixture_seeded_grant_with_real_read_credential`；它验证真实 ACL 回读与授权流程，不冒充人类评审或本轮浏览器 OAuth 登录实测。T-A07 非作者决定来自本文件评审者，不来自这些测试账号。

两组材料可用于本轮固定候选 staging 的可信结果、合并及相关分项。它们不能替代本轮完整 CI 故障矩阵、B08 接收正反例或 D05 有发现的工具样例，也不代表任意用户代码、生产平台或完整 AC-PUSH/CI/ISO/GATE 已通过。

## 官方情报、前置与源码一致性

评审者读取 [intelligence.json](intelligence.json)、[官方原始 JSON 来源与快照](intelligence-provenance.json)及[预登记摘要](baseline/snapshot-pins.json)，独立在本地临时目录重放 `verify_intelligence.verify`：PASS，`stale_at_48h=REJECTED`。四个既定公开坐标中，旧 minimist 的高危漏洞、flatmap-stream 的独立恶意包记录以及两个负例符合预期。15 个 HTTPS 元数据回执、OpenSSF 固定提交、快照摘要与预登记来源摘要一致；没有下载、安装或执行这些包。情报检查只覆盖明确的四坐标，不宣称全生态覆盖或发行者签名认证。

四项直接和传递前置见 [dependencies.json](dependencies.json)、[PR 快照](prerequisite-prs.json)。直接前置的受限完成声明及实际历史评审存在；D04 交接的历史 NOT_RUN、C08 历史 FAIL/NOT_RUN 均仍保留，不把 task done 或 PR 已合并当成本次重新运行。八个主要依赖 PR 的 merge 均为公共基线祖先。

[source-equivalence.json](source-equivalence.json) 现已绑定 `984350b65f8ad968462025eb996284e2ca93b434`。评审者独立比较 baseline 的全部 318 个导出输入及 Git 差异：只有七个已列出的 D04 回归、探针、采集器、测试和说明文件改变，`infra/` 与 `services/` 无改动；99 个 C08 运行输入与当前源码完全一致。baseline 结果只适用于这些等价字节，D04 改变部分必须使用新副本另验。

## 最终接收条件

整体独立决定暂为 **pending**。尚需接收并逐项核对当前源码的完整 D04、B08、D08/D05 本轮实际执行、故意失败/未知/过期/覆盖缺口与清理失败拒绝、最终健康和零残留原件，以及 T-A07 最终证据矩阵、三份交接和里程碑/P1 选择记录。作者自述、材料检查器成功或历史通过均不能替代这些条件。全部满足后，评审者才更新限定于“单服务器受限演示阶段”的最终决定。
