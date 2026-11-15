# T-A06 核心与固定 CI 演示

本任务只汇总并复跑受审无害输入的分项检查，不重建 B/C/D 模块。交付于真实 Draft [PR #24](https://github.com/herspacefly/LuoJiaKaiYuan/pull/24)，分支 `codex/T-A06-herspacefly-controlled-demo`，创建时源码提交 `d79d5ce`。当前处于实施与缺陷交接阶段，**不是 Done**；本次 CI 已发现真实失败，不能用 B05 历史 PASS 替代。公共基线为 `ef56f016d5b703853f68bc083c337d14c36f767b`，演示驱动首次被测提交为 `58f40fa71228beaed116fff6d4c1cb6f79a1a832`。

## 演示与证据顺序

1. 接收[六项正式前置及展示输入](dependencies.json)，核对[实际范围、凭据注入位置和操作边界](dependency-notes.md)。六项正式前置均已合并；B05 只作为 CI 展示条件，不增加为 M2 正式前置。
2. 运行 [core_demo.py](core_demo.py) 的 `plan`，不启动服务；[本次计划](core-plan.json) 明确列出四个已有检查入口。`run` 需要精确、干净的源码提交、本地 Docker socket 和显式临时写入开关，报告目录必须是新目录。
3. B03：自动创建临时组织、公私库、五角色及模板，展示 HTTPS/SSH clone/push、branch/tag/fork、README/history/diff、Issue 生命周期、PR 评论/修改请求/独立批准、签名 Squash 和原生保护/撤权。C02：最小 scope、分页、无权隐藏、读写与撤 Token。D02：目标为核心五角色正反例，本次仍有失败。C03：本次 53 项原生登录、OAuth/PKCE、会话/CSRF、逐请求 ACL、撤权/撤 Token 和上游不可用拒绝通过。
4. 四个核心套件**分别创建并销毁自己的临时实例**。本机跑 B03/C02/D02；C03 需要 Linux 内部 DB 网桥，使用服务器 T-A06 专属临时副本。它们不是同一实例端到端联调，也不是常驻主平台开放验收。
5. CI 按[固定样例步骤](ci-steps.md)，先检查 B04 的实际身份、资源边界、空执行池、原平台健康及受审字节，再复用 B05 的 `actions_suite.py`。`collect_ci.py` 使用 Workbench，禁止自定义实例、URL、凭据或工作流；只取回既有脱敏报告。
6. [ci_demo.py](ci_demo.py) 默认只核对[历史受审清单](approved-fixtures.json)，[归档核验结果](ci-archived-audit.json)的 PASS 只表示材料一致，`current_ci_execution=NOT_RUN`。只有当次 suite/after/collection 三份材料、六场景、两准入反例、SHA/日志、身份撤销及清理全部满足时，才给当次分项通过。

## 可运行命令

在仓库根目录执行；不接收真实 Token，探针自己准备并撤销临时身份。

```bash
python3 docs/acceptance/evidence/T-A06/core_demo.py plan
uv venv --python /usr/bin/python3.12 docs/acceptance/evidence/T-A06/.local/venv
uv pip install --python docs/acceptance/evidence/T-A06/.local/venv/bin/python --require-hashes -r services/integration/c03/requirements.lock
docs/acceptance/evidence/T-A06/.local/venv/bin/python docs/acceptance/evidence/T-A06/core_demo.py run --allow-disposable-write --source-commit "$(git rev-parse HEAD)" --output-dir docs/acceptance/evidence/T-A06/runs/new-core
python3 docs/acceptance/evidence/T-A06/ci_demo.py --report docs/acceptance/evidence/T-A06/runs/new-archived-audit.json
python3 docs/acceptance/evidence/T-A06/collect_ci.py --allow-disposable-write --output-dir docs/acceptance/evidence/T-A06/runs/new-ci
python3 -m unittest discover -s docs/acceptance/evidence/T-A06 -p 'test_*.py' -v
```

`core_demo.py --suite b03 --suite c02 --suite d02` 可选择本机子集；C03 使用含哈希锁依赖的解释器，且操作系统能访问自己临时实例内部 DB 网桥。不能将 Docker Desktop 的网桥不可达解释成正确拒权，也不能把远端 URL 传给本地 Docker 驱动。

`collect_ci.py` 只复用已有 `/opt/luojia/b05-demo` 和 B04 运行时，不安装/重启它们。所有源码和现役配置要与受审材料一致；任何漂移先停止。256 MiB 可用执行盘、512 MiB 宿主可用内存是本次微型固定样例的额外运行前余量检查，不是产品容量承诺。传输超时会保留失败收据与远端精确目录，不假称任务结束或清理成功。

## 本次发现与交接

- CI 首次复跑：见 [suite](runs/ci-20261115/ci-suite.json)、[事后状态](runs/ci-20261115/ci-after.json)、[采集收据](runs/ci-20261115/ci-collection.json)。已完成五执行场景和 `unknown-sha`/`workflow-tamper` 两准入反例，后续 PR 场景失败：`native job not queued before runner start`。主平台 ID/启动时间未变，临时实例删除，执行池无容器/卷。采集命令的事后调用退出 124，虽已有 `ok=true` 文件，仍按失败记录。
- 定位：`infra/runner/actions_suite.py::run_candidate` 在启动 Runner 前只查一次精确 head/event；失败时未保存匹配数量/状态，不能断言现场一定由异步延迟造成。合成输入已复现“候选延迟可见导致误拒”的脆弱点。
- 交 B：可应用[coordination.patch](coordination.patch) 在原有 60 秒有界等待内只等待精确 head/event，重复候选、已开始/终态仍拒绝；[7 项合成复现](test_b05_queue.py)检查补丁与原行为。当前只交补丁，未改 B 的文件、未在现役部署应用；跨目录修改遵守 `AGENTS.md` 第 5 节授权边界。应用后必须重跑完整六场景和两反例，不能删测试或以原绿报告代替。
- 核心结果：[本机 B03/C02/D02](runs/core-local-20261115/core-results.json)、[服务器 D02/C03](runs/core-server-20261115/core-results.json)与[Workbench 来源收据](runs/core-server-20261115/collection.json)。服务器直连官方依赖下载超时后先确认并停止本任务 uv 进程，改为本机按原哈希锁选择 CPython3.12/manylinux2_28 的固定依赖，校验压缩包 SHA 后通过 Workbench 安装到本任务私有 venv；未修改系统或共享 Python。
- 新采集器初审的三项问题及修复回应见 [review-findings.json](review-findings.json)。非作者最初结论是 changes_requested；修订后限定源码技术复核已通过；真实失败及领域验收仍待完成，不冒签 B/C/D。

## 分项判定与限制

| 验收 | 本轮实际证据与边界 |
| --- | --- |
| AC-CORE | 本次 B03 的 15 项受控核心操作 PASS；完整状态来源/候选/最终 ref 保护不由原生 Squash/保护规则推出 |
| AC-AUTH | 本次 C03 53 项 PASS；D02 本机在 4 项身份检查后公开库匿名 contents API=500，服务器首次因临时 PostgreSQL 启动失败，均未记权限通过；未来任务/历史报告授权不伪造通过 |
| AC-API | 本次 C02 PASS（含真实分页、scope、隐藏、撤销与明确的故障代理）；429/重试是明确测试代理，不是原平台生产限流 |
| AC-CI | 当次固定场景有真实失败，整体本轮 CI 不通过；原生页面 URL 和精确 SHA 在 suite 中，临时实例销毁后链接只作历史定位 |
| C07 复核 | [当次静态复核](c07-recheck.json)检查原能力材料一致性；没有重跑危险或原平台接收实验，完整可信合并仍 NO_GO |
| secret / SAST / SCA / 恶意包 / AI | CI 演示链路均 NOT_RUN；D08 历史真实密钥扫描不是已接 CI，也不代替其他扫描或模型 |

缺失、失败、过期、覆盖不足或来源不可信的必需结果不放行。`trusted_luojia_ci=NOT_ISSUED`；未完成 C08 不宣传可信合并通过。原平台的用户写入与 Actions 未由本任务开放。危险 payload、逃逸、任意不可信代码与额外部署路线不属于本轮任务或阻塞。

三份交接见 [PROGRESS](../../../planning/ai-handoffs/T-A06/PROGRESS.md)、[BLOCKED](../../../planning/ai-handoffs/T-A06/BLOCKED.md)、[handoff.json](../../../planning/ai-handoffs/T-A06/handoff.json)。
