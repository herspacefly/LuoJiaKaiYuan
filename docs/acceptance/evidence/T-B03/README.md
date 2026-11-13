# T-B03 核心协作证据

日期：2026-11-10。目标：在一次性 Gitea 中验证 B03 核心协作、五类身份和原生保护规则。本轮修复 PR #17 审查发现的四项问题，保留后续任务边界。

## 本轮实际结果

| 证据 | 环境/范围 | 结果 |
| --- | --- | --- |
| [collaboration.json](collaboration.json) | Docker Engine 29.9.2 / API 1.56，WSL2/Desktop，原生 amd64，Gitea 28.3.0 | 15 项 PASS，2 项后续门禁 NOT_RUN；临时资源清理 PASS |
| [unit-tests.txt](unit-tests.txt) | 本地 114 项，其中 B03 33 项 | PASS；含临时 Git 签名及协议替身，不代表真实服务 |
| [verification.json](verification.json) | 四项修复、故意失败回归及环境兼容问题 | 本轮结果索引 |
| [review-fixes.md](review-fixes.md) | 审查结论、修复证据、恢复限制 | 技术自检；不冒充 D 的人工评审 |
| [closeout.json](closeout.json) | PR #17 合并、文件树等价与精确清理 | PASS；保留 PR 恢复引用和其他任务现场 |
| [user-authorization.md](user-authorization.md) | 当前会话负责人明确授权继续本 PR、自行合并和任务清理 | 仅用于 B03 本轮结项 |

真实覆盖：组织/三支团队、公私库、五角色 API/Git 权限、HTTPS/SSH clone/push、branch/tag/fork、README/目录/两次提交历史/diff/blame、真实 Issue/PR 模板、Issue 生命周期、保护分支、普通直推与带签名的非快进强推拒绝、作者自批拒绝、请求修改阻塞、另一账号批准、禁用 merge 方法拒绝、Squash 单父/tree/内容/服务端 SSH 签名、读者撤权与恢复。仓库管理员是普通账号；另验证其不能读未分配私有库，团队撤权会拒绝访问，显式权限重算后恢复管理权。

管理员团队恢复需要 [操作说明](../../../../infra/platform/collaboration.md) 中列明的 Gitea 28.3.0 权限重算；不把自动恢复描述为已通过。过期批准与正式 reviewer request 等字段已配置，未将字段回读当作其全部动态场景通过。

T-C08 可信来源/候选绑定/反重放/最终 ref，以及 T-C07/T-B08 全写入口接收保护继续 `NOT_RUN`。本轮不代表完整 AC-CORE/AUTH/GATE/PUSH、生产/跨机、扫描/CI 或模型验收。

## 复跑与结果使用

```bash
python3 -m unittest discover -s infra/platform -p 'test_*.py' -v
python3 infra/platform/verify_collaboration.py --check-policy
python3 infra/platform/verify_collaboration.py \
  --report docs/acceptance/evidence/T-B03/collaboration.json
```

本轮实际将真实报告写入 `/tmp/luojia-pr17-real.json`，核对成功、清理及输入摘要后逐字节复制到本目录；没有修改报告内容。命令及结果见 verification.json。报告先写本次 FAIL，完整成功及清理结束才写 PASS；命令失败、摘要不匹配、旧报告或缺覆盖均不得放行。核对 handoff 的 source commit 和报告输入摘要，不沿用历史结果。
