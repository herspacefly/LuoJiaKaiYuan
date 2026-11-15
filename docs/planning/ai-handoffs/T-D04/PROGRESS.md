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
