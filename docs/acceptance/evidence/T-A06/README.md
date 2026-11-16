# T-A06 核心与固定 CI 演示

本轮交付单服务器、固定受审无害样例的核心与 CI 分项演示，沿用 [PR #24](https://github.com/herspacefly/LuoJiaKaiYuan/pull/24) 与分支 `codex/T-A06-herspacefly-controlled-demo`。最终入口是 [acceptance.json](acceptance.json)：它绑定本次真实报告、执行前环境、逐项目清理及非作者源码复核；独立证据复核见 [acceptance-review.json](acceptance-review.json)。本轮通过不代表完整 AC-CORE/AUTH/API/CI、安全门禁或生产验收通过。

六项正式前置及依赖 PR/SHA 见 [dependencies.json](dependencies.json) 和 [dependency-notes.md](dependency-notes.md)。B05 仅为 CI 展示技术条件，不新增为 M2 正式前置。公共开工基线为 `ef56f016d5b703853f68bc083c337d14c36f767b`；B03/C02/C03 的实际源码为 `58f40fa71228beaed116fff6d4c1cb6f79a1a832`，D02 最终服务器源码为 `602ac91892bdf2418a2b64b4ccefb20ad21e97c6`，修复后的 CI 源码提交为 `3525f3c3c0e264028f1a44db586fcd2b20fc628c`。A06当轮验收器核对这些提交的相关运行字节；后续D04修订和现役复验以[D04证据](../T-D04/README.md)为准，不改写本页历史验收材料。

## 本次真实结果

| 分项 | 实际结果与证据 | 范围说明 |
| --- | --- | --- |
| AC-CORE | B03 [15 项 PASS](runs/core-local-20261115/b03.json) | HTTPS/SSH、组织/团队、仓库、Issue/PR、原生保护/签名 Squash 与撤权；报告中其余两项仍 NOT_RUN |
| AC-API | C02 [14 项主检查、6 项故障检查 PASS](runs/core-local-20261115/c02.json) | 真分页、scope、无权隐藏、读写/撤 Token；429/重试使用明确故障代理，不是生产限流证明 |
| AC-AUTH | C03 [53 项 PASS](runs/core-server-20261115/c03.json) | 登录、OAuth/PKCE、会话/CSRF、逐请求 ACL、撤权/撤 Token、上游故障拒绝 |
| AC-AUTH 五角色 | D02 服务器 root [174/174 PASS、exit0、清理 PASS](runs/d02-root-final/d02.json)；本机 UID1000 [174/174 PASS](runs/d02-local-repaired/real.json) | 服务器报告是最终索引输入；包含 80 核心格和 94 专项检查，未放宽预期状态或重试 5xx |
| AC-CI 固定样例 | [6 执行场景 + 2 准入反例 PASS](runs/ci-release-collected/ci-suite.json)，[独立阅读器核验 PASS](runs/ci-release-collected/ci-audit.json) | 提交/PR、排队、日志/精确 SHA、成功/故意失败/取消/超时/清理故障及恢复；未知 SHA/改写 workflow 在执行前拒绝 |
| 环境与清理 | [执行前准入](environment-verified.json)、[14:31 执行结束状态](runs/ci-release-collected/ci-after.json)、[10 个精确项目清理查询](cleanup-verified.json) | 原平台三容器 ID/启动时间/健康不变，B04 专用容器/卷为空，临时 CI 实例/专网已删除 |
| C07 复核 | [静态复核](c07-recheck.json) | 原能力材料一致；未重新运行接收实验，完整可信合并仍 NO_GO |
| secret / SAST / SCA / 恶意包 / AI | NOT_RUN | 未接到本演示链路；D08 历史扫描不代填当次状态 |

四个核心套件分别创建并销毁自己的临时实例，并非同一常驻实例的端到端联调。每次 CI 作业使用新专用容器/tmpfs，六个环境 ID 各不相同，作业网络为 `none`。临时 Gitea 的专属控制面 ingress 桥绑定 `127.0.0.1`；控制面与执行作业的网络/权限分别核对。原生页面 URL 与精确 SHA 留在 suite，实例已销毁，链接只作历史定位。

## 运行与复核

在干净、精确提交的仓库根目录运行。默认 `plan` 和归档 `ci_demo.py` 只读，不启动服务；真实入口须显式允许临时写入。

```bash
python3 docs/acceptance/evidence/T-A06/core_demo.py plan
uv venv --python /usr/bin/python3.12 docs/acceptance/evidence/T-A06/.local/venv
uv pip install --python docs/acceptance/evidence/T-A06/.local/venv/bin/python --require-hashes -r services/integration/c03/requirements.lock
```

本机 UID1000、Docker 可用时选核心子集，不把 Docker Desktop 不可达的内部 DB 网桥误当权限拒绝：

```bash
docs/acceptance/evidence/T-A06/.local/venv/bin/python docs/acceptance/evidence/T-A06/core_demo.py run --allow-disposable-write --source-commit "$(git rev-parse HEAD)" --suite b03 --suite c02 --suite d02 --output-dir docs/acceptance/evidence/T-A06/runs/new-local-core
```

C03 在可访问自有临时 DB 网桥的 Linux 环境运行；服务器 root 可选择 `--suite d02 --suite c03`，使用私有哈希锁 venv。D02 的签名检查要求支持 `ssh-keygen -Y`；本次从已锁定 Gitea 镜像提取现代工具和对应库，仅向该进程 PATH 注入，来源/文件摘要见 [keygen-toolchain.json](keygen-toolchain.json)，未改系统包或共享 Python。

CI 使用 Workbench 和服务器已有受控 B04/B05，不安装或重启原服务。执行前核对全部受审字节、专用 daemon/containerd/数据根、cgroup、loop 文件系统、空池及原平台身份。固定样例所需的额外余量是执行盘 256 MiB、宿主可用内存 512 MiB，不是产品容量承诺。

```bash
python3 docs/acceptance/evidence/T-A06/collect_ci.py --allow-disposable-write --output-dir docs/acceptance/evidence/T-A06/runs/new-ci
python3 docs/acceptance/evidence/T-A06/ci_demo.py --report docs/acceptance/evidence/T-A06/runs/new-archived-audit.json
python3 -m unittest discover -s docs/acceptance/evidence/T-A06 -p 'test_*.py' -v
python3 -m unittest discover -s infra/runner/tests -p 'test_*.py' -v
python3 -m unittest discover -s tests/integration/permissions -p 'test_*.py' -v
python3 docs/acceptance/evidence/T-A06/check_delivery.py
```

当次 CI 的只读复核使用以下三份输入；归档模式的 PASS 不代表本次执行：

```bash
python3 docs/acceptance/evidence/T-A06/ci_demo.py --suite-report docs/acceptance/evidence/T-A06/runs/ci-release-collected/ci-suite.json --after-report docs/acceptance/evidence/T-A06/runs/ci-release-collected/ci-after.json --collection-receipt docs/acceptance/evidence/T-A06/runs/ci-release-collected/ci-collection.json --report docs/acceptance/evidence/T-A06/.local/recheck.json
```

执行证据只在真实检查后 24 小时窗口内作为新鲜准入输入；超过窗口须重新执行/采集并复核，不改旧报告日期。历史验收结论及原始失败仍保留。

## 修复、传输恢复与历史

用户已[明确授权](user-authorization.md)本任务所需的 B/D 配套修复和交付；未替成员签署决定。修复均在本 PR：

- `tests/integration/permissions/`：root 对新建私有 fixture 的固定 9 文件先完整校验，再通过同一文件描述符调整为容器 UID1000；目录0700/文件0600，不接受链接/FIFO/宽权限。5xx 仍失败，仅导出固定分类和响应摘要。`jsonschema` 只在真正的离线 Schema 检查时导入，运行时 174 格覆盖校验仍完整执行。
- `infra/runner/actions_suite.py`：精确 head/event 有界等待，重复/已运行/终态仍拒绝；临时专网与容器保存 ID 并核对双标签后清理，改名/替换不能伪报空；PR 创建前正30秒阻塞排空准备事件；两份受审 build context 文件显式0644，兼容022/077 umask，私有目录0700/控制配置0600。预期镜像始终严格锁为 `sha256:886e0076b335d3489cd190b445ee2d80490390e6c0df1dbd249f4446596ed73d`。
- `approved-fixtures-v1.json` 保留历史清单字节；v2 仅允许独审的当前 suite delta。历史 B04/B05 handoff/工具锁未被改写。源码部署回执为 `ci-source-install*.json`，最终 [build 安装回执](ci-source-install-build.json)对应提交3525f3c。

最终远端仅启动一次，目录为 `/opt/luojia/b05-demo/.local/ta06-ccc07043dff7`。Workbench 状态查询中断后，[原 FAIL 收据](runs/ci-release/ci-collection.json)原样保留；只读取得[同一 PID 的 launch/status](runs/ci-release-collected/remote-completion.json)、suite 和 after 后，形成[新恢复收据](runs/ci-release-collected/ci-collection.json)，明确 `resubmitted=false`。真实完成时间为 `2026-11-15T14:31:00Z`，两个退出码均0。

准入环境记录使用原 before 文件的实际写入时间 `14:29:35.382803Z`，显式 `phase=pre_execution`，绑定原文件摘要；不是事后声称服务器全局空闲。另一任务的 C04 fixture 于 `14:33:46Z` 创建，晚于本次结束，见[原样现场](unexpected-fixture-observation.json)。该实例未被删除或改名，也未把它从原始现场清单中抹掉。

最初核心汇总与 CI 报告仍为 FAIL，保留在 `runs/core-local-20261115/`、`runs/core-server-20261115/`、`runs/ci-20261115/`；最终索引逐项选择实际通过的子报告，不把旧集合整体改绿。CI 中间失败及诊断、镜像0982不符而被拒的 `runs/ci-accepted/` 均保留。历史 D02 匿名 API500 未再现，不声称其根因已修复。原 [coordination.patch](coordination.patch) 只是最初提案，不是当前应再应用的补丁。

## 交接边界

[最终源码评审](review-final-source.json)绑定修复及核验器精确字节，独立执行本地测试；[最终证据评审](acceptance-review.json)独立重算本次报告/恢复链/索引。它们是非作者 AI 技术复核，未冒签 B/C/D 人类或 GitHub Approve，也未声称评审者独立复跑了服务器作业。

`trusted_luojia_ci=NOT_ISSUED`，C07 完整可信合并仍 NO_GO；C08 未完成时不宣传可信合并通过。D04、C04/C08 可消费 suite 中的 run/job/log、精确 head/workflow/payload/镜像、环境、撤销和分离的执行/清理状态，按各自前置开展后续工作。扫描/AI、生产、任意不可信代码和危险实验不列本轮待办。

三份交接见 [PROGRESS](../../../planning/ai-handoffs/T-A06/PROGRESS.md)、[BLOCKED](../../../planning/ai-handoffs/T-A06/BLOCKED.md)、[handoff.json](../../../planning/ai-handoffs/T-A06/handoff.json)。
