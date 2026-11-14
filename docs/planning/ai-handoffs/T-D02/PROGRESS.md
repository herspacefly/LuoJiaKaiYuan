# T-D02 执行记录

开工理解（2026-11-14）：
1. 目标为单服务器受限演示的 Gitea 核心 ACL，覆盖五身份与 Web/HTTPS/SSH/API。
2. A05/C01 提供开发基础，B03/C02 已合入，复用其真实实现而不重建平台。
3. 当前主平台保持维护关闭；使用 B03 严格 guard 的全新一次性本地实例。
4. 无害纯文本 fixture，bootstrap 与测试身份分离，所有测试 Token/key 同等能力。
5. 先实现与本地回归，再真实公私库矩阵、撤权/撤 Token/不可达、独立技术评审。
6. 不修改 B/C 目录；若发现跨模块缺陷，交复现及可应用补丁。
7. CI/扫描/商业模型及扩展会话/报告不由本任务核心 ACL 推导。
8. 三层状态分别核验；非作者及权限领域评审未满足不标 Done，不自批自合。

执行：当前基线 `f92d02102332d22a36d587f9554c71f0bf479d15`，分支 `codex/T-D02-JJLR7-core-permissions`。默认 Docker context 指向不可用 Windows pipe，显式 `DOCKER_CONTEXT=default` 可连接本地 Linux Engine 29.9.2；未改变用户全局 context。

## 实施与检查

- 分支 `codex/T-D02-JJLR7-core-permissions`；[已合并 PR #20](https://github.com/herspacefly/LuoJiaKaiYuan/pull/20)，目标 `ZhiXieYunShu(Zhang)`。基线 `f92d021`；正式被测源码 `6bedf6ca4b189c6d34d6559305ed09142b988380`，source_dirty=false。
- 交付 B03 guard 下的一次性实例复用、同 scope/可写 key 独立账号、官方 SSH key 所有权证明、五角色矩阵与 fail-closed 证据检查器。仅改 tests 与 T-D02 自有证据/交接，未改 B/C 模块。
- 本次33项单元/合成反例 PASS；正式174项真实检查 PASS，精确项目容器/卷/网络及凭据工作区清理 PASS。见 `docs/acceptance/evidence/T-D02/{unit-tests.txt,real-permissions.json}`；开发失败和dirty源码全量试跑保留在 history，不替代正式证据。
- 排查修复覆盖404隐藏私库、Cookie/REST认证差异、SSH write拒绝分类、单位权限与无序数组、报告字段、key.user/所有权证明、精确合并权限405和原head的有界GET就绪等待；没有删/跳过用例、放宽策略或重复提交合并POST。
- 正式报告绑定镜像/配置摘要、全部源码hash、角色/请求/状态、候选与ref及数据归属；HTTP、SSH、同凭据撤权、Token撤销和真实上游停复均已执行。已有B02停止实例和卷保留，未操作云服务器。
- 非作者AI技术复核独立记录；原正式人工评审等待已由用户专项授权豁免。implementation_ready=true、integration_ready=true、acceptance_ready=true；按用户专项授权已合并结项。
- 新增部署配置/安装依赖/数据库迁移/跨模块修复：无。A06可接核心分项；C03/C06/D09接续扩展会话与历史报告对象级授权，不把核心成功扩大为完整AC-AUTH/CI/生产验收。

当前终态：2026-11-14 用户专项授权后 PR #20 已合并、本任务 Done；此前待评审/Draft 描述为合并前历史。人工签署未冒填，现役结论与授权见 ../../acceptance/evidence/T-D02/closeout.md。
