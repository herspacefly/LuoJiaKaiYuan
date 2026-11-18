# PR35 / PR37 组合交付验证

负责人要求完成两个 PR 的修复与合入，采用 AI 技术审查，不要求人工评审。本轮没有 GitHub APPROVE 或人工签字声明。

运行验证源码为 `3e7de510d84d1b8cbb03be3653045ad9293b05d8`。随后集成 B07 的默认分支 `0ff045f7f7659676ea8879b91521a02da43e918e`，组合候选为 `1118e2e2b69f9864f8d211ca52560db0b8bd4f55`；99 个受测运行文件逐项相同。冲突仅涉及开发指南、任务清单和接收说明中的证据指针；保留 B07 新代码/升级回退证据与 C08 受测正文，没有改写旧报告摘要。

## 本轮实际结果

- C08 本地 71、C04 75、C03 44、C09 49、scanner 124 项通过；平台 149 项中普通用户 12 项 root 用例跳过，服务器 root 单独 35 项全通过。
- 正式 B08 同步器直接参与实际 Gitea staging，两组 152+153=305 项通过。
- C08 真实 OAuth/HTTPS/数据库/迁移与 UI/审批/撤权 93 项通过，非 TESTING 组合应用启动通过。
- C09 串行原生集成 136 项、清理与原容器保持均通过。之前并发维护导致的失败和本机附加失败均保留。
- C08/C09 当前交付检查、28 份交接 Schema、11 个 Schema 拒绝样例、4 个结项材料拒绝样例通过。
- 全新克隆的 C08/C09 检查通过，证明不依赖本机游离 Git 对象；两 PR 使用 merge commit 保留实际受测提交祖先。
- 同步 B07 后重跑 integration 预检通过；A05 文档检查通过（37 任务、123 矩阵、1903 相对文件链接）。
- Workbench 后查：现役三服务 healthy，开发 CA HTTPS 检查 pass，专用运行时无作业，本轮 staging 零残留。

原件、SHA、执行命令及本轮范围见 [C08 当前结项](../../acceptance/evidence/T-C08/final/review.md)、[摘要](../../acceptance/evidence/T-C08/final/closeout.json)与[验证记录](../../acceptance/evidence/T-C08/final/validation.json)。

C08 在固定受审候选、单服务器 staging 范围完成；原生非 clean 报告继续保守拒绝，有限例外的本轮验证范围为协议层。现役生产适配器、任意输入和整个集成库恢复仍按各自任务实施，合并不自动部署。

两个 PR 的实时合入状态以 [PR #35](https://github.com/herspacefly/LuoJiaKaiYuan/pull/35) 和 [PR #37](https://github.com/herspacefly/LuoJiaKaiYuan/pull/37) 为准。原主工作区的两处暂存改动、B07 和 C08 工作树与运行配置保留，本轮不再做分支清理。
