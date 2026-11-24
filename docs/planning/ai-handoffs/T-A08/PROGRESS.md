# T-A08 进度

## 本轮部署交付

- 按最新指令只处理实际启动问题：修复固定端口冲突，使用 ECS 上 B07 已有的 Python 3.12 和操作身份。
- 核心候选 `0aea2ca` 已在新项目部署，`18443` 三服务健康，停止后重新启动并通过 HTTPS 检查。原 `8443` 健康且容器 ID 未变。
- D07 不执行。CI、恢复/升级和独立评审本轮不阻塞核心部署，均未运行。

## 开工理解（2026-11-19）
1. 只交付单服务器固定受审无害样例的发布准备与维护交接包。
2. 先核对默认分支、已有成果和 B07/D07，再整理版本、命令、限制与证据。
3. B07 已合入且具受限实测；D07 尚无交接，不能开始本任务真实复现。
4. 固定集成源码与配置摘要，复用 B07 唯一手册，不新建部署方案。
5. 仅写 README、docs 交接说明、T-A08 证据与本目录；不修改 B/C/D 实现。
6. 先做静态检查与拒绝用例，真实部署、CI、恢复和成员复现保留 NOT_RUN。
7. 主要风险为旧报告/旧服务器导出与当前源码漂移、秘密附件及越界验收。
8. 正常推任务分支并维护唯一 Draft；前置与独立评审未齐不标 Done。

## 恢复记录（2026-11-24，Hermes Agent）
1. 目标不变：继续 PR #39，不重做已交资料。
2. 顺序：fetch 全部 ref → merge 同步默认分支 → 刷新候选与摘要 → 复跑本地检查 → 只读核对服务器 → 更新交接 → 推原分支并更新 Draft。
3. 风险：候选漂移；D07 仍缺；服务器通道异常时不绕过主机密钥校验。

- 默认分支已前进到 `f9687c07d33d025226bf679195805822bf4810c9`（A07 #40、C06 #38、D09 #41 合并，53 个运行文件变化），PR #39 显示 CONFLICTING。以 merge 同步（`db34b49`），只解决 backlog 中 T-A08 一行：保留基线 T-D10 文案与本任务 T-A08 状态。未重写公开历史。
- 原候选 `feaad04` 运行目录漂移，检查器正确失败。候选改为 `f9687c0`/tree `f47fd60`；33 份原摘要逐一核对不变，新增 A07/C06/D09 交接与 C06 锁共 37 份。reproduce.md 补充 B08 新的 `--d08-root` 仓库根校验。
- 本地复核全部按预期：16 项单元、准备包、B07 两级预检、32 份交接/11 反例、A05 全仓检查通过；严格前置仍退出 3（D07 缺失）。证据在 `docs/acceptance/evidence/T-A08/refresh-2026-11-24/`。
- 服务器只读探测未成功：Workbench 3 次失败（EOF/TLS 超时），SSH 主机密钥与 known_hosts 不符被拒；未修改 known_hosts，服务器上未执行命令。
- D07 仍为 Planned 且无交接；其前序已全部 Done。T-A08 状态仍为 true/false/false。


## 范围调整（2026-11-24，Hermes Agent）

用户于 2026-11-24 确认取消 T-D07；本轮不再等待，也不代做。A08 保留真实复现与非作者评审。

接手顺序：核对原 PR 与本地提交，统一前置及证据口径，复跑检查后更新原 Draft。主要风险是把服务器健康误当作候选绑定或验收。

- 更新 `check_package.py`：移除 D07 依赖检查，检查器现在返回 `PASS_PREPARATION_ONLY`，不再显示 BLOCKED。
- 更新 `package.json`：移除 D07 依赖声明，补充用户决策说明。
- Workbench 已恢复：服务器只读核查通过，三容器健康，三个目标目录存在，但并非完整候选导出，Gitea 28.3.0 健康。
- 服务器为导出快照而非 git 仓库，b05-demo 包含 `infra/runner/actions_suite.py`、`.local/venv`，无 `scripts/` 目录。
- 本地复跑通过：17 项单元、准备包（exit 0）、`--require-prerequisites`（当前 B07 元数据齐，exit 0；缺 B07 的单元反例仍必须 exit 3）、B07 两级预检、32 份交接/11 反例、A05 文档检查。Workbench 以项目 CA 验证现役 HTTPS 健康接口，HTTP 200；不证明候选已部署。
- 剩余阻塞：另一成员实际复现 NOT_RUN，非作者评审 NOT_RUN，真实 CI/恢复 NOT_RUN。

## 已核实输入（首版 2026-11-19）

- 工作区初始干净，只有一个工作树；默认分支先从 d525388 快进到 `feaad04bc9fd19b14686b9600a55e15b31041886`。
- origin fetch/push 均为 `git@github.com:herspacefly/LuoJiaKaiYuan.git`；插件和 `git ls-remote --symref origin HEAD` 一致确认默认分支。
- GitHub 精确标题搜索没有已有 T-A08/T-D07 PR；创建 `codex/T-A08-herspacefly-release-handoff`，不创建重复 PR。
- 已读取用户列出的规范/模板/计划/验收/安全/开发/矩阵资料及 B07、D04、C09 实物。README 已是 28 项完成，用户提示中的 13 项是旧快照，不回改统计。
- B07 来源 `6e4399b2b74183b316da6a9b9c9d9b0c4129904d`，PR #36 已集成；其 AI 技术审核和人类未演练分别保留。
- D07 仍为 Planned；不启动服务器、扫描、CI、模型或恢复，不代做 A07/C06/D09/D07。

## 本次交付与核验

- 新增 `docs/releases/single-server-demo/`：明确候选提交/tree、平台镜像、33 份来源摘要、实际语言/生态/规则/时效、受审生成器、全部维护入口和限制；复用 B07/C09 原手册。
- 新增 T-A08 只读检查器与 16 项可信合成 Git 回归；缺 D07 时严格模式退出 3，双前序元数据齐也不签发验收通过。
- 首轮 16 项回归、33 份摘要、B07 两级只读预检、29 份 handoff/11 反例、A05 全仓文档与八个 CLI 参数核对均实际通过。原始输出及命令/退出码在本任务证据目录，不把元数据通过记为真实联调。
- README、docs 索引及任务表只同步 T-A08 入口/状态；没有修改平台、服务、策略、依赖或他任务历史证据。本任务有可执行检查器，按混合改动走唯一任务分支/PR。
- 三层状态为 true/false/false；D07、另一成员新复现和非作者评审仍未齐，AC-RELEASE BLOCKED。当前无运行依赖、迁移或临时凭据附件。

## 提交与远程交接

- 准备包及被检查源码提交为 `eecff6f3c94d89df1239b6c046f4bdaccfeb9ad7`；运行代码候选仍为 `feaad04bc9fd19b14686b9600a55e15b31041886`，二者职责不同。
- 已正常推送 `codex/T-A08-herspacefly-release-handoff`，创建真实 [Draft PR #39](https://github.com/herspacefly/LuoJiaKaiYuan/pull/39)，基线 `ZhiXieYunShu(Zhang)`；未合并、不标 Done。
- 推送前 fetch、origin/认证账号、完整提交范围、暂存差异、敏感模式及两类 diff check 已核对。文档回填后再次核验 package/Schema/A05，证据为 `precommit-check.json`；严格前置继续退出 3。
- 本次只有本任务分支及 PR 远程动作；没有标签、公开发布或生产操作。没有创建服务器工作区、临时凭据、服务或容器；单元测试自己的临时 Git 目录由 TemporaryDirectory 回收。
- 补推前一次跟踪引用比较退出 128：本地 fetch refspec 只覆盖默认分支，未执行后续 push。显式正常 fetch 本任务 ref、核对远端祖先和差异后补推成功；不改配置、不强推。真实 Draft 和远端 `1f0cec1` 已由插件复核，见 `publication.json`；该回执之后的提交仅补充交付记录。
