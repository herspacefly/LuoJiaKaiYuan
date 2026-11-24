# T-A08 发布准备与交接证据

首版 2026-11-19（Codex），2026-11-24 刷新（Hermes Agent），均协助 A 张宇翔，Asia/Shanghai。范围为单服务器固定受审无害演示的发布准备。当前代码候选 `f9687c07d33d025226bf679195805822bf4810c9`（原 `feaad04…` 已被取代），所有新检查均标记 T-A08 工作区/提交；不把前序任务的历史结果当本次执行。

入口：[交接包](../../../releases/single-server-demo/README.md)、[版本/配置/37 份摘要](../../../releases/single-server-demo/package.json)、[另一成员复现步骤](../../../releases/single-server-demo/reproduce.md)、[三份交接](../../../planning/ai-handoffs/T-A08/handoff.json)。

当前核心部署实测见 [core-deployment.json](core-deployment.json)。以下基线与恢复时的记录为历史结果，不替代最新核心部署。

## 本地复跑

从仓库根运行，Python 3.12 标准库即可，无新增依赖：

```bash
python3 -B -m unittest discover -s docs/acceptance/evidence/T-A08 -p 'test_*.py' -v
python3 -B docs/acceptance/evidence/T-A08/check_package.py
python3 -B docs/acceptance/evidence/T-A08/check_package.py --require-prerequisites
python3 -B scripts/tb07_preflight.py check --level local
python3 -B scripts/tb07_preflight.py check --level integration
python3 -B scripts/check_handoffs.py --self-test
git diff --check
git diff --cached --check
```

最后一个 Python 命令使用已有锁定 jsonschema 检查环境，依赖真源为 `services/integration/c08/requirements-check.lock`。单元测试创建并销毁自己的临时 Git 仓库；Git 测试对象是合成数据，无远端、平台、扫描器或 workflow 执行。覆盖 staged/unstaged/删除/模式/新增文件漂移、摘要与树错误、路径逃逸/链接、断链、缺前序/原件/就绪/评审和未合并来源；B07 元数据存在也不产生验收 PASS。

默认检查退出 0 只可记录 `PASS_PREPARATION_ONLY`；当前严格前置模式仅检查 B07；缺失或不符合时退出 3/BLOCKED。D07 已取消。检查器不判定情报当前新鲜度或审批真实性，不提供发布、合并或生产放行接口。B07 预检只读源码/交接，不等于新部署。

## 实测记录与边界

当前命令和实际结果见 [resume-2026-11-24/checks.json](resume-2026-11-24/checks.json)，基线复核保留于 [refresh-2026-11-24/checks.json](refresh-2026-11-24/checks.json)，首轮记录保留在本目录 `checks.json`；每份输出均由本次命令采集。静态和单元证据只证明准备包一致及拒绝行为，不声明真实平台通过。`check_package.py` 只输出脱敏路径/元数据，不打印 diff 或秘密，不覆盖旧报告。

2026-11-24 刷新结果：PR #39 以 merge 同步默认分支 `f9687c0`（含 A07/C06/D09 合并），只解决了 backlog 中 T-A08 行冲突；候选改为 `f9687c0`，33 份原摘要不变，新增 A07/C06/D09 交接与 C06 锁共 37 份。16 项合成回归、准备包检查、B07 local/integration 预检、32 份交接 Schema 及 11 个反例、A05 全仓检查（37 项任务、123 项矩阵、2154 个相对文件链接、24 项安全映射）均实际通过；严格前置模式仍实际退出 3/BLOCKED，D07 缺失。

首轮（2026-11-19，候选 `feaad04`）实际结果：16 项合成回归通过；33 份来源摘要及五个运行目录一致；B07 local/integration 两级只读预检通过；29 份交接 Schema 及 11 个拒绝样例通过；A05 全仓检查通过（37 项任务、123 项矩阵、1947 个相对文件链接、24 项安全映射）；八个文档 CLI 参数与源码声明一致。严格前置检查实际退出 3/BLOCKED，D07 缺失。本次未增加运行依赖或数据库迁移。

准备包提交为 `eecff6f3c94d89df1239b6c046f4bdaccfeb9ad7`，已通过 [Draft PR #39](https://github.com/herspacefly/LuoJiaKaiYuan/pull/39)交接；初次执行时该提交尚在工作区，checks.json 同时记录当时 HEAD 和检查器/清单摘要。其后回填仅调整交接/PR 元数据，复核见 `precommit-check.json` 及 `handoff-refresh-check.json`，不冒称重复运行未改变的 CI/扫描或前序测试。

远程交接与一次缺跟踪引用的本地比较失败、原因及恢复操作见 [publication.json](publication.json)。只推本任务分支并创建 Draft，未改变远程管理设置；后续仅有文档/交接提交，不改变受检运行字节。

| 本任务真实检查 | 状态/原因 |
| --- | --- |
| 空白演示项目启动、健康、持久化和日志 | NOT_RUN；另一成员复现未执行 |
| 固定成功/故意失败、准入反例与实际销毁 | NOT_RUN；未启动 CI，先核对前置及部署字节 |
| 同一 checkpoint 恢复、升级回退及 B08/SC-09 | NOT_RUN；B07 历史报告另存，不复用为本次结果 |
| 另一成员演练、非作者评审、A 的最终范围签署 | NOT_RUN；需绑定本次源码和新证据 |

2026-11-24 首次曾尝试只读核对服务器（身份、固定路径、`docker ps`、磁盘）：Workbench 三次连接失败（session resolve EOF / TLS 握手超时），SSH 备用入口因主机密钥与 known_hosts 不符被客户端拒绝；未修改 known_hosts、未接受新密钥，该轮没有执行服务器命令。随后 Workbench 恢复，见[只读观察](refresh-2026-11-24/server-probe.json)；恢复后另用项目 CA 验证健康接口，未证明候选部署。本任务未启停服务、未调用模型、未获取新官方情报、未运行扫描或真实 CI。AC-RELEASE 仍为 NOT_RUN：另一成员实际复现和非作者评审未执行。T-D07 经用户决定跳过，不再列为阻塞。B07 已合入的来源与受限技术审核可用于资料整理，不能继承其自主合并授权或冒签人类意见。
