# T-D04 进度

1. 目标：证明固定受审无害输入的单服务器 CI 身份、容器边界、限额与销毁；不宣称生产或任意代码安全。
2. 顺序：核对依赖与实物 → B04 基础复核 → B05 作业正反例 → 故障/残留 → 非作者技术复核与人的独立决定。
3. 开发前置 A05/D01、联调前置 B05 均已合入；基线 ef56f016d5b703853f68bc083c337d14c36f767b。
4. 当前任务分支 codex/T-D04-JJLR7-ci-isolation；无既有 D04 PR；原 D08 分支保留，未夹带其未合入提交。
5. 只写 tests/integration/ci_isolation、T-D04 证据与交接；Runner 缺陷交可应用补丁，不擅改 B 目录。
6. 验证：本地可信合成/协议替身与服务器固定无害作业分开，缺失/失败不放行。
7. 风险：共机资源须保留余量；只故障注入自有执行组件；秘密仅留 root 私有目录，不进入证据。
8. 当前结论：实施中，人的独立决定 pending；作者不签他人批准。

## 2026-11-15 开工核对

- `git status --short --branch` 干净，原分支 T-D08；`git log -1 --oneline` 为 66fa6b6。
- `git ls-files`、`git worktree list --porcelain` 已核对；唯一工作树为当前目录；origin fetch/push 均为指定协作库。
- fetch 后远端默认分支为 `ZhiXieYunShu(Zhang)`；GitHub 连接身份 JJLR7。D04 搜索无既有 PR。
- A05、D01、B04、B05 交接已核验；B05 #22 合入 2b974e89f6dcbdda5ac2888ef45d346ff9f01264，运行源码 78068bc6e74f6305e04330055302fc5534b83478。
- Workbench 只读检查：专用运行时 active，平台三容器 healthy；内存 available 2814MiB，专用 2GiB 文件系统仅占用 6%；当前无专用作业容器。
- 非作者 AI b04_audit 已独立核对基础源码与历史原始结果，技术允许再次受限复核；历史结果不作为本次重跑。

## 实测发现、授权与修复

- B04固定5场景实际PASS，随后专用daemon重启回收原始检查完成；新增网络前后核对发现docker0消失，原平台3容器仍健康。该当前范围缺陷交B，未恢复/重启平台。
- 原生取消API单通道真实复现timed_out，旧suite手动Event辅助的取消PASS不替代该结果；精确状态查询修复已在本轮私有副本真实复验cancelled+clean。
- 原生task Token真实跨库404/设置403，自库status/refs201；保持native_token_least_privilege=false，job无Token+断网替代路径的边界单独验证。
- 两个启动失败created残留已按精确ID、双标签与D04私有挂载救援删除；B补丁加入partial-create回收。CPU/内存/PID/tmpfs、额外进程、全局并发、控制器重启/创建/启动故障均记录真实结果。
- 用户明确授权“应用两文件补丁并复验”，记录见configuration-authorization.md。仅改B actions_demo.py/actions_suite.py，未扩大运行时网络授权。
- 同步前发现共享B05 actions_suite.py有并行未提交差异c05126ec；断言前停止，无覆盖。改用D04私有已审源码导出和独立锁定venv，见deployment-isolation.md，不继承并行副本的验收。
- 首次提交因Git身份未配置失败，已复用本成员旧提交中一致且与认证JJLR7匹配的仓库级noreply身份；未改全局配置。54514ba封存D04首版；未向默认分支或MVP提交。
- 最新完整正反例及独立评审尚在收束；BLOCKED只列运行时维护范围与人的决定，不把范围外部署/危险实验列待办。
