# T-D03 合并与清理核对

2026-11-09，Asia/Shanghai。执行依据：[本次用户专项授权](user-confirmation.md)。D03输入准备与本地验证已完成；原审查P2已修复。B/C具名人工意见、真实扫描/平台接收/可信合并/CI/隔离执行和动态探针仍NOT_RUN。

## 合并事实

- [PR #13](https://github.com/herspacefly/LuoJiaKaiYuan/pull/13) 已Squash合入 `ZhiXieYunShu(Zhang)`，合并提交 `fe9aba61e5c6f3ca40f3471cc73a2dafa2e1ba0c`；远端API返回merged=true/state=closed。
- 验证源码 `0cb9437f0c496c7a72b97f57de32e90766cec02e`，PR最后head `51250bc60a424a1907264a477130be45d49523eb`。`git diff --exit-code <PR-head> <merge>` 为0，全部合入文件与已验证树一致。
- 31项本地测试PASS，文档/Schema与差异检查PASS。GitHub提交状态、PR触发workflow和正式review列表为空，未伪造自动绿勾或GitHub Approve；合并使用本次用户范围授权，未改保护/权限/默认分支/可见性。
- Squash使 `git cherry -v` 仍显示4个原提交为 `+`，不能仅靠祖先关系判定删除。已结合PR合并事实、整个树等价、remote pull ref和worktree归属核对：`refs/pull/13/head` 仍指向最后head，其历史可恢复原4个提交。

## 已核对并清理

| 对象 | 结果与依据 |
| --- | --- |
| 远程 `refs/heads/codex/T-D03-d-safe-fixtures` | 删除前API核对精确SHA为51250bc，PR已合并、整树等价、pull ref可恢复；通过现有gh认证DELETE，删除后ls-remote不再返回该分支 |
| 本地 `refs/heads/codex/T-D03-d-safe-fixtures` | 移除对应干净worktree后，用 `git update-ref -d <ref> <expected-SHA>` 精确删除，不依赖Squash祖先判定 |
| 本地跟踪 `refs/remotes/origin/codex/T-D03-d-safe-fixtures` | 仅删除已核实远端不存在且旧SHA为51250bc的缓存；未执行广泛prune |
| `/tmp/luojia-d03-fix-20261109` | `git worktree remove` 正常移除，无force；只有本次忽略的Python缓存，全部正式产物已提交并合入 |
| `/tmp/luojia-d03-review-jitvwaet` | 对214个原导出文件逐一核对Git blob与原head一致，无独有改动；额外静态报告等于原正式报告，其余为本次Python缓存；已移除 |
| `/tmp/luojia-d03-regression-red-20261109.txt`、`/tmp/luojia-d03-regression-green-20261109.txt` | 原始RED结果已保留regression-red.txt（仅规范行尾空格）；完整GREEN保留unit-output.txt，临时副本已移除 |

本次结项文档在 `/tmp/luojia-d03-closeout-20261109` 独立worktree提交并正常推送默认分支，推送后移除该临时worktree及其Python缓存。不会为在文件中记录“本文件提交SHA”而递归增加提交。

保留：正式fixtures/固定OID/摘要、完整测试与日志、授权/复核/交接和PR历史；历史 `MVP`；主工作区的B02分支与全部未提交改动。主工作区仍在 `codex/T-B02-qwqwq397-controlled-platform`，未切分支、reset、stash、清理或覆盖B02文件。默认分支本地引用随本次独立结项worktree正常同步。

## 下游交接

使用 `d03-fixtures-v1.1`，89样例/91refs/250对象；`source_commit`和新的expected-manifest摘要必须一起记录。C07/B08按transactions目标初态建授权临时目标；D08验证原生规则/历史/ignore，D05验证SAST/SCA及情报与覆盖。它们的真实执行继续受B04及相应门禁约束，不能以D03 Done推导运行验收或安全通过。
